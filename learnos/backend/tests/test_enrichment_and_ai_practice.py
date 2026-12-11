import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_admin_enrichment_draft_publish_and_ai_practice(client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
    # Mock external connectors so no network calls are made
    async def fake_mdn(query: str):
        return [{"title": "MDN HTTP", "url": "https://developer.mozilla.org/en-US/docs/Web/HTTP", "source_name": "MDN Web Docs", "resource_type": "documentation", "description": "HTTP basics"}]

    async def fake_gh(slug: str, name: str):
        return []

    async def fake_tavily(subj: str, name: str):
        return []

    async def fake_yt(subj: str, name: str):
        return [{"title": "HTTP Crash Course", "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "source_name": "TechChannel", "resource_type": "video", "description": "Video"}]

    async def fake_llm(prompt: str, temperature: float = 0.3):
        if "Design a comprehensive, beginner-to-advanced curriculum" in prompt:
            return {
                "modules": [
                    {
                        "name": "Process Management",
                        "description": "Processes, threads, and scheduling.",
                        "topics": [
                            {
                                "name": "Processes & Threads",
                                "description": "How OS manages execution units.",
                                "difficulty": "beginner",
                                "estimated_minutes": 25,
                                "concepts": [
                                    {"title": "What is a Process?", "markdown": "A process is a program in execution."},
                                    {"title": "Threads vs Processes", "markdown": "Threads share memory within a process."},
                                ],
                                "mermaid_diagram": "flowchart LR\n  Process --> Thread1\n  Process --> Thread2",
                                "code_example": {"language": "python", "code": "import threading\nprint(threading.active_count())"},
                                "mcqs": [
                                    {
                                        "question_text": "What do threads within the same process share?",
                                        "difficulty": "easy",
                                        "explanation": "Threads share heap memory and open file descriptors.",
                                        "options": [
                                            {"option_text": "Address space and heap memory", "is_correct": True},
                                            {"option_text": "Separate CPU hardware", "is_correct": False},
                                        ],
                                    }
                                ],
                            }
                        ],
                    }
                ]
            }
        if "revision_cheatsheet" in prompt:
            return {
                "concepts": [
                    {"title": "Edge Cases & Headers", "markdown": "### Edge Cases\nAlways validate headers."}
                ],
                "mermaid_diagram": "flowchart LR\n  Client --> Server",
                "code_example": {"language": "javascript", "code": "console.log('ok');"},
                "revision_cheatsheet": "- Key point 1",
            }
        if "THEORY" in prompt:
            return {
                "questions": [
                    {
                        "question_text": "Why must sensitive operations happen on the backend?",
                        "difficulty": "easy",
                        "model_answer": "Frontend code is visible to users, so auth and payments must run on secure servers.",
                        "explanation": "Server-side execution protects secrets and logic.",
                        "source_quote": "Frontend code is visible to users - anyone can inspect it!",
                    }
                ]
            }
        if "grading a student's written answer" in prompt:
            return {
                "verdict": "correct",
                "score": 90,
                "feedback": "Accurate explanation covering client visibility.",
                "model_answer": "Frontend code is visible to users, so sensitive operations must run on the server.",
            }
        return {
            "questions": [
                {
                    "question_text": "What does the backend hide from browser inspection?",
                    "difficulty": "easy",
                    "explanation": "Business logic and credentials stay on the server.",
                    "source_quote": "Backend code runs on secure servers, hidden from users",
                    "options": [
                        {"option_text": "Business logic and sensitive operations", "is_correct": True},
                        {"option_text": "HTML layout tags", "is_correct": False},
                    ],
                }
            ]
        }

    monkeypatch.setattr("app.services.enrichment.enrichment_service.fetch_mdn_docs", fake_mdn)
    monkeypatch.setattr("app.services.enrichment.enrichment_service.fetch_github_official_docs", fake_gh)
    monkeypatch.setattr("app.services.enrichment.enrichment_service.fetch_tavily_resources", fake_tavily)
    monkeypatch.setattr("app.services.enrichment.enrichment_service.fetch_youtube_videos", fake_yt)
    monkeypatch.setattr("app.services.enrichment.enrichment_service.generate_json", fake_llm)
    monkeypatch.setattr("app.services.ai.ai_practice_service.generate_json", fake_llm)

    # 1. Admin enriches a topic -> creates pending draft
    await client.post("/api/auth/login", json={"email": "admin@learnos.dev", "password": "Admin123!"})
    topic = (await client.get("/api/topics/backend-introduction")).json()
    enrich_res = await client.post(f"/api/admin/topics/{topic['id']}/enrich")
    assert enrich_res.status_code == 201
    draft = enrich_res.json()
    assert draft["is_published"] is False
    assert len(draft["resources"]) == 2

    # 2. Student cannot see unpublished draft yet
    await client.post("/api/auth/login", json={"email": "student@learnos.dev", "password": "Student123!"})
    lessons_before = (await client.get(f"/api/topics/{topic['id']}/lessons")).json()
    assert all(l["id"] != draft["id"] for l in lessons_before)

    # 3. Admin publishes draft -> student can now see it
    await client.post("/api/auth/login", json={"email": "admin@learnos.dev", "password": "Admin123!"})
    pub = await client.post(f"/api/admin/lessons/{draft['id']}/publish")
    assert pub.status_code == 200
    assert pub.json()["is_published"] is True

    await client.post("/api/auth/login", json={"email": "student@learnos.dev", "password": "Student123!"})
    lessons_after = (await client.get(f"/api/topics/{topic['id']}/lessons")).json()
    assert any(l["id"] == draft["id"] for l in lessons_after)

    # 4. Student generates grounded Theory question and submits answer for AI grading
    gen_res = await client.post(
        f"/api/topics/{topic['id']}/questions/generate",
        json={"question_type": "theory", "count": 1},
    )
    assert gen_res.status_code == 200
    generated = gen_res.json()
    assert len(generated) == 1
    q_id = generated[0]["id"]

    grade_res = await client.post(
        f"/api/questions/{q_id}/attempt-theory",
        json={"answer_text": "Because browser code is visible to everyone."},
    )
    assert grade_res.status_code == 200
    graded = grade_res.json()
    assert graded["verdict"] == "correct"
    assert graded["score"] == 90.0
    assert graded["is_correct"] is True


@pytest.mark.asyncio
async def test_bootstrap_empty_subject_curriculum(db_session, monkeypatch: pytest.MonkeyPatch):
    from sqlalchemy import select
    from app.models.curriculum import Subject
    from app.services.enrichment.enrichment_service import _bootstrap_subject_curriculum

    async def fake_mdn(q: str):
        return []

    async def fake_tavily(s: str, q: str):
        return []

    async def fake_yt(s: str, q: str):
        return [{"title": "OS Intro", "url": "https://www.youtube.com/watch?v=123", "source_name": "YT", "resource_type": "video", "description": "OS"}]

    async def fake_llm(prompt: str, temperature: float = 0.3):
        return {
            "modules": [
                {
                    "name": "OS Basics",
                    "description": "Core OS concepts",
                    "topics": [
                        {
                            "name": "Processes",
                            "description": "Process lifecycle",
                            "difficulty": "beginner",
                            "estimated_minutes": 20,
                            "concepts": [
                                {"title": "Process States", "markdown": "New, Ready, Running, Waiting, Terminated."},
                            ],
                            "mermaid_diagram": "flowchart LR\n  Ready --> Running",
                            "code_example": {"language": "c", "code": "int pid = fork();"},
                            "mcqs": [
                                {
                                    "question_text": "Which state runs on the CPU?",
                                    "difficulty": "easy",
                                    "explanation": "Running state.",
                                    "options": [
                                        {"option_text": "Running", "is_correct": True},
                                        {"option_text": "Terminated", "is_correct": False},
                                    ],
                                }
                            ],
                        }
                    ],
                }
            ]
        }

    monkeypatch.setattr("app.services.enrichment.enrichment_service.fetch_mdn_docs", fake_mdn)
    monkeypatch.setattr("app.services.enrichment.enrichment_service.fetch_tavily_resources", fake_tavily)
    monkeypatch.setattr("app.services.enrichment.enrichment_service.fetch_youtube_videos", fake_yt)
    monkeypatch.setattr("app.services.enrichment.enrichment_service.generate_json", fake_llm)

    os_subj = (await db_session.execute(select(Subject).where(Subject.slug == "os"))).scalar_one()
    created = await _bootstrap_subject_curriculum(db_session, os_subj)
    assert len(created) == 1
    assert created[0].name == "Processes"

