import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_student_domain_subtopics_preview_and_build(client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
    async def fake_llm(prompt: str, temperature: float = 0.3):
        if "Suggest 6 to 8 major subtopics" in prompt:
            return {
                "subtopics": [
                    {
                        "name": "Backend Introduction",
                        "description": "HTTP basics",
                        "difficulty": "beginner",
                        "recommended": True,
                        "topics": [{"name": "HTTP Lifecycle", "description": "Request and response flow"}],
                    },
                    {
                        "name": "Rust Ownership",
                        "description": "Borrow checker",
                        "difficulty": "intermediate",
                        "recommended": True,
                        "topics": [{"name": "Borrowing Rules", "description": "Immutable and mutable references"}],
                    },
                ]
            }
        if "Organize the domain" in prompt:
            return {
                "subject_name": "Custom Backend & Rust Path",
                "subject_description": "Combined learning path.",
                "modules": [
                    {
                        "name": "Core Foundations",
                        "description": "Foundational topics",
                        "topics": [
                            {
                                "name": "Backend Introduction",
                                "description": "HTTP basics",
                                "difficulty": "beginner",
                                "estimated_minutes": 20,
                                "prerequisite_names": [],
                            },
                            {
                                "name": "Rust Ownership",
                                "description": "Memory safety",
                                "difficulty": "intermediate",
                                "estimated_minutes": 30,
                                "prerequisite_names": ["Backend Introduction"],
                            },
                        ],
                    }
                ],
            }
        return {
            "concepts": [{"title": "Overview", "markdown": "Detailed concept."}],
            "mermaid_diagram": "flowchart LR\n  A --> B",
            "code_example": {"language": "rust", "code": "fn main() {}"},
            "mcqs": [],
        }

    async def fake_bg_build(*args, **kwargs):
        return None

    monkeypatch.setattr("app.services.enrichment.path_builder_service.generate_json", fake_llm)
    monkeypatch.setattr("app.api.paths.run_progressive_path_build", fake_bg_build)

    # Login as student (no admin needed!)
    await client.post("/api/auth/login", json={"email": "student@learnos.dev", "password": "Student123!"})

    # 1. Suggest subtopics
    sub_res = await client.post("/api/paths/suggest-subtopics", json={"domain": "Backend", "learning_mode": "scratch"})
    assert sub_res.status_code == 200
    assert len(sub_res.json()["subtopics"]) == 2

    # 2. Preview (must NOT create subject yet)
    subjects_before = (await client.get("/api/subjects")).json()
    prev_res = await client.post(
        "/api/paths/preview",
        json={"domain": "Backend", "selected_subtopics": ["Backend Introduction", "Rust Ownership"], "learning_mode": "scratch"},
    )
    assert prev_res.status_code == 200
    preview = prev_res.json()
    topics_prev = preview["modules"][0]["topics"]
    assert topics_prev[0]["in_library"] is True
    assert topics_prev[1]["in_library"] is False

    subjects_after_preview = (await client.get("/api/subjects")).json()
    assert len(subjects_after_preview) == len(subjects_before)

    # 3. Confirm & Build
    build_res = await client.post("/api/paths/build", json=preview)
    assert build_res.status_code == 202
    built = build_res.json()
    assert built["subject_name"] == "Custom Backend & Rust Path"
    assert built["total_topics"] == 2

    # 4. Appears in student's paths
    my_paths = (await client.get("/api/paths/my")).json()
    assert any(p["subject_id"] == built["subject_id"] for p in my_paths)

    # 5. Student can delete their own learning path
    del_res = await client.delete(f"/api/paths/subjects/{built['subject_id']}")
    assert del_res.status_code == 204
    my_paths_after = (await client.get("/api/paths/my")).json()
    assert all(p["subject_id"] != built["subject_id"] for p in my_paths_after)
