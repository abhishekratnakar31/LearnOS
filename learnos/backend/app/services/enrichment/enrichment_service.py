import asyncio
from datetime import datetime, timezone
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.curriculum import (
    DifficultyLevel,
    IngestionJob,
    Lesson,
    LessonResource,
    LessonSection,
    Module,
    SectionType,
    Subject,
    Topic,
)
from app.models.practice import Question, QuestionDifficulty, QuestionOption, QuestionType
from app.services.ai.ai_practice_service import generate_grounded_questions
from app.services.ai.llm_provider import generate_json
from app.services.enrichment.connectors import (
    fetch_github_official_docs,
    fetch_mdn_docs,
    fetch_tavily_resources,
    fetch_youtube_videos,
)


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:180] or "topic"


async def enrich_topic_as_draft(
    db: AsyncSession,
    topic_id: int,
    auto_publish: bool = False,
    generate_mcqs: bool = True,
) -> Lesson:
    """
    Fetch external docs, web tutorials, and YouTube videos for a topic,
    synthesize increased bite-sized concepts + Mermaid diagram + MCQs,
    and save as Draft (or published if auto_publish=True).
    """
    res = await db.execute(
        select(Topic)
        .where(Topic.id == topic_id)
        .options(
            selectinload(Topic.module).selectinload(Module.subject),
            selectinload(Topic.lessons).selectinload(Lesson.sections),
        )
    )
    topic = res.scalar_one_or_none()
    if not topic:
        raise ValueError("Topic not found")

    subject_name = topic.module.subject.name if topic.module and topic.module.subject else "Software Engineering"
    existing_notes = "\n\n".join(
        f"## {sec.title}\n{sec.content}"
        for l in topic.lessons
        if l.is_published
        for sec in l.sections
    )[:8000]

    mdn_res, gh_res, tavily_res, yt_res = await asyncio.gather(
        fetch_mdn_docs(f"{subject_name} {topic.name}"),
        fetch_github_official_docs(topic.slug, topic.name),
        fetch_tavily_resources(subject_name, topic.name),
        fetch_youtube_videos(subject_name, topic.name),
    )
    all_resources = mdn_res + gh_res + tavily_res + yt_res

    external_context = "\n\n".join(
        f"[{r['source_name']}] {r['title']}: {r['description']}" for r in (mdn_res + gh_res + tavily_res)
    )[:8000]

    synthesized: dict | None = None
    try:
        prompt = f"""You are a senior technical curriculum author for LearnOS.
Combine the student's existing notes with the retrieved official documentation to create rich, bite-sized enrichment concepts for "{topic.name}" in "{subject_name}".

Return ONLY valid JSON:
{{
  "concepts": [
    {{
      "title": "short subtopic title",
      "markdown": "clear, detailed Markdown explanation with examples"
    }}
  ],
  "mermaid_diagram": "valid Mermaid diagram syntax without ```mermaid fences illustrating {topic.name}",
  "code_example": {{
    "language": "javascript",
    "code": "practical code example (or empty string if non-coding topic)"
  }},
  "revision_cheatsheet": "bulleted summary + interview points in Markdown"
}}

Existing Notes:
{existing_notes or "No existing notes yet."}

Retrieved External Sources:
{external_context or "No external docs retrieved."}
"""
        synthesized = await generate_json(prompt, temperature=0.3)
    except Exception:
        synthesized = None

    pos_base = len(topic.lessons) + 1
    review_state = "published" if auto_publish else "pending_review"

    first_created: Lesson | None = None
    if synthesized and synthesized.get("concepts"):
        for idx, c in enumerate(synthesized["concepts"][:3]):
            c_lesson = Lesson(
                topic_id=topic.id,
                title=str(c.get("title", f"{topic.name} — Deep Dive {idx + 1}"))[:220],
                introduction="",
                learning_objectives=f"Master {c.get('title', topic.name)}.",
                estimated_minutes=6,
                position=pos_base + idx,
                is_published=auto_publish,
                source_origin="hybrid_enriched",
                review_status=review_state,
            )
            db.add(c_lesson)
            await db.flush()
            if first_created is None:
                first_created = c_lesson
            db.add(
                LessonSection(
                    lesson_id=c_lesson.id,
                    title=c_lesson.title,
                    section_type=SectionType.THEORY,
                    content=str(c.get("markdown", "")),
                    position=1,
                )
            )
            if idx == 0 and synthesized.get("mermaid_diagram"):
                diagram = str(synthesized["mermaid_diagram"]).strip()
                db.add(
                    LessonSection(
                        lesson_id=c_lesson.id,
                        title="Architecture & Flow Diagram",
                        section_type=SectionType.VISUAL,
                        content=f"```mermaid\n{diagram}\n```",
                        position=2,
                    )
                )
            if idx == 0 and synthesized.get("revision_cheatsheet"):
                db.add(
                    LessonSection(
                        lesson_id=c_lesson.id,
                        title="Revision Cheat Sheet & Interview Points",
                        section_type=SectionType.INTERVIEW_POINTS,
                        content=str(synthesized["revision_cheatsheet"]),
                        position=3,
                    )
                )

        code_obj = synthesized.get("code_example") or {}
        if isinstance(code_obj, dict) and str(code_obj.get("code", "")).strip():
            code_lesson = Lesson(
                topic_id=topic.id,
                title="Code Examples & Implementation (Enriched)",
                introduction="",
                learning_objectives=f"Practical implementation of {topic.name}.",
                estimated_minutes=6,
                position=pos_base + 10,
                is_published=auto_publish,
                source_origin="hybrid_enriched",
                review_status=review_state,
            )
            db.add(code_lesson)
            await db.flush()
            db.add(
                LessonSection(
                    lesson_id=code_lesson.id,
                    title="Implementation",
                    section_type=SectionType.CODE,
                    content=str(code_obj["code"]),
                    language=str(code_obj.get("language", "javascript")),
                    position=1,
                )
            )
    else:
        first_created = Lesson(
            topic_id=topic.id,
            title=f"{topic.name} — Enriched Resources",
            introduction=f"External references and videos retrieved for {topic.name}.",
            learning_objectives=f"Explore external docs and videos for {topic.name}.",
            estimated_minutes=10,
            position=pos_base,
            is_published=auto_publish,
            source_origin="hybrid_enriched",
            review_status=review_state,
        )
        db.add(first_created)
        await db.flush()
        db.add(
            LessonSection(
                lesson_id=first_created.id,
                title="Retrieved External Resources",
                section_type=SectionType.REFERENCES,
                content=(
                    "External documentation and tutorial videos are linked below. "
                    "Configure `GEMINI_API_KEY` in `.env` for AI-synthesized concepts, diagrams, and MCQs."
                ),
                position=1,
            )
        )

    assert first_created is not None
    for r in all_resources:
        db.add(
            LessonResource(
                lesson_id=first_created.id,
                title=r["title"][:220],
                resource_type=r["resource_type"][:60],
                source_name=r["source_name"][:120],
                url=r["url"][:500],
                description=r["description"][:500],
            )
        )

    await db.commit()

    if generate_mcqs and auto_publish:
        try:
            await generate_grounded_questions(db, topic.id, QuestionType.MCQ, count=2)
        except Exception:
            pass

    await db.refresh(first_created)
    return first_created


async def _bootstrap_subject_curriculum(db: AsyncSession, subject: Subject) -> list[Topic]:
    """
    When a subject has no modules/topics yet, fetch external context and use LLM
    to automatically create Modules, Topics, bite-sized Lessons, Diagrams, and MCQs.
    """
    mdn_res, tavily_res, yt_res = await asyncio.gather(
        fetch_mdn_docs(subject.name),
        fetch_tavily_resources(subject.name, "complete syllabus core concepts"),
        fetch_youtube_videos(subject.name, "full course fundamentals"),
    )
    ext_context = "\n".join(f"- {r['title']}: {r['description']}" for r in (mdn_res + tavily_res))[:6000]

    prompt = f"""You are a senior curriculum architect for LearnOS.
Design a comprehensive, beginner-to-advanced curriculum for the subject "{subject.name}" ({subject.description}).
Use the external context below where relevant.

Return ONLY valid JSON:
{{
  "modules": [
    {{
      "name": "Module Name",
      "description": "1-sentence description",
      "topics": [
        {{
          "name": "Topic Name",
          "description": "1-sentence overview",
          "difficulty": "beginner" | "intermediate" | "advanced",
          "estimated_minutes": 25,
          "concepts": [
            {{
              "title": "Bite-sized subtopic title",
              "markdown": "Detailed Markdown explanation with bullet points and examples"
            }}
          ],
          "mermaid_diagram": "valid Mermaid diagram (flowchart TD or sequenceDiagram) without ```mermaid fences",
          "code_example": {{
            "language": "python",
            "code": "clean practical code snippet if applicable, else empty string"
          }},
          "mcqs": [
            {{
              "question_text": "...",
              "difficulty": "easy" | "medium",
              "explanation": "...",
              "options": [
                {{"option_text": "...", "is_correct": true}},
                {{"option_text": "...", "is_correct": false}},
                {{"option_text": "...", "is_correct": false}}
              ]
            }}
          ]
        }}
      ]
    }}
  ]
}}

Create 3 modules with 3 topics each. Keep each concept concise, clear, and practical.
External Context:
{ext_context or "Standard industry & college curriculum."}
"""
    blueprint = await generate_json(prompt, temperature=0.35)
    created_topics: list[Topic] = []
    total_minutes = 0

    for m_idx, m_data in enumerate(blueprint.get("modules", []), start=1):
        mod = Module(
            subject_id=subject.id,
            name=str(m_data.get("name", f"Module {m_idx}"))[:160],
            description=str(m_data.get("description", "")),
            position=m_idx,
        )
        db.add(mod)
        await db.flush()

        for t_idx, t_data in enumerate(m_data.get("topics", []), start=1):
            t_name = str(t_data.get("name", f"Topic {t_idx}"))[:180]
            diff_raw = str(t_data.get("difficulty", "beginner")).lower()
            diff = DifficultyLevel(diff_raw) if diff_raw in ("beginner", "intermediate", "advanced") else DifficultyLevel.BEGINNER
            est = int(t_data.get("estimated_minutes", 25))
            total_minutes += est

            topic = Topic(
                module_id=mod.id,
                name=t_name,
                slug=_slugify(f"{subject.slug}-{t_name}"),
                description=str(t_data.get("description", "")),
                difficulty=diff,
                estimated_minutes=est,
                position=t_idx,
                is_published=True,
            )
            db.add(topic)
            await db.flush()
            created_topics.append(topic)

            concepts = t_data.get("concepts", [])
            for c_idx, c_data in enumerate(concepts, start=1):
                lesson = Lesson(
                    topic_id=topic.id,
                    title=str(c_data.get("title", f"{t_name} — Part {c_idx}"))[:220],
                    introduction="",
                    learning_objectives=f"Understand {c_data.get('title', t_name)}.",
                    estimated_minutes=6,
                    position=c_idx,
                    is_published=True,
                    source_origin="hybrid_enriched",
                    review_status="published",
                )
                db.add(lesson)
                await db.flush()
                db.add(
                    LessonSection(
                        lesson_id=lesson.id,
                        title=lesson.title,
                        section_type=SectionType.THEORY,
                        content=str(c_data.get("markdown", "")),
                        position=1,
                    )
                )
                if c_idx == 1:
                    if t_data.get("mermaid_diagram"):
                        db.add(
                            LessonSection(
                                lesson_id=lesson.id,
                                title="Visual Architecture",
                                section_type=SectionType.VISUAL,
                                content=f"```mermaid\n{str(t_data['mermaid_diagram']).strip()}\n```",
                                position=2,
                            )
                        )
                    for r in (mdn_res + tavily_res + yt_res)[:4]:
                        db.add(
                            LessonResource(
                                lesson_id=lesson.id,
                                title=r["title"][:220],
                                resource_type=r["resource_type"][:60],
                                source_name=r["source_name"][:120],
                                url=r["url"][:500],
                                description=r["description"][:500],
                            )
                        )

            code_obj = t_data.get("code_example") or {}
            if isinstance(code_obj, dict) and str(code_obj.get("code", "")).strip():
                code_lesson = Lesson(
                    topic_id=topic.id,
                    title="Code Examples & Implementation",
                    introduction="",
                    learning_objectives=f"Implement {t_name} in code.",
                    estimated_minutes=8,
                    position=len(concepts) + 1,
                    is_published=True,
                    source_origin="hybrid_enriched",
                    review_status="published",
                )
                db.add(code_lesson)
                await db.flush()
                db.add(
                    LessonSection(
                        lesson_id=code_lesson.id,
                        title="Implementation",
                        section_type=SectionType.CODE,
                        content=str(code_obj["code"]),
                        language=str(code_obj.get("language", "python")),
                        position=1,
                    )
                )

            for q_data in t_data.get("mcqs", []):
                q_diff_raw = str(q_data.get("difficulty", "easy")).lower()
                q_diff = QuestionDifficulty(q_diff_raw) if q_diff_raw in ("easy", "medium", "hard") else QuestionDifficulty.EASY
                q = Question(
                    topic_id=topic.id,
                    question_text=str(q_data["question_text"]),
                    question_type=QuestionType.MCQ,
                    difficulty=q_diff,
                    explanation=str(q_data.get("explanation", "")),
                    marks=2,
                    learning_objective=t_name,
                    is_published=True,
                    is_ai_generated=True,
                )
                db.add(q)
                await db.flush()
                opts = q_data.get("options", [])
                if opts and not any(o.get("is_correct") for o in opts):
                    opts[0]["is_correct"] = True
                for opt in opts:
                    db.add(
                        QuestionOption(
                            question_id=q.id,
                            option_text=str(opt["option_text"]),
                            is_correct=bool(opt.get("is_correct", False)),
                        )
                    )

    if total_minutes > 0:
        subject.estimated_minutes = total_minutes
    await db.commit()
    return created_topics


async def run_subject_enrichment_job(
    db_factory,
    job_id: int,
    subject_id: int,
    auto_publish: bool = True,
) -> None:
    """
    Background task:
    - If Subject has no topics yet, auto-generates Modules, Topics, Lessons, Diagrams & MCQs!
    - If Subject already has topics, enriches every topic with increased concepts, visuals, resources & MCQs!
    """
    async with db_factory() as db:
        job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
        if not job:
            return
        try:
            subject = (await db.execute(select(Subject).where(Subject.id == subject_id))).scalar_one_or_none()
            if not subject:
                raise ValueError("Subject not found")

            topics_res = await db.execute(
                select(Topic)
                .join(Module, Topic.module_id == Module.id)
                .where(Module.subject_id == subject_id, Topic.is_published.is_(True))
                .order_by(Module.position, Topic.position)
            )
            topics = topics_res.scalars().all()

            if not topics:
                job.total_topics = 1
                await db.commit()
                created = await _bootstrap_subject_curriculum(db, subject)
                job.total_topics = len(created)
                job.completed_topics = len(created)
            else:
                job.total_topics = len(topics)
                await db.commit()
                for idx, topic in enumerate(topics, start=1):
                    await enrich_topic_as_draft(
                        db,
                        topic.id,
                        auto_publish=auto_publish,
                        generate_mcqs=True,
                    )
                    job.completed_topics = idx
                    await db.commit()

            job.status = "completed"
            job.completed_at = datetime.now(timezone.utc)
            await db.commit()
        except Exception as exc:
            job.status = "failed"
            job.error_message = str(exc)[:500]
            job.completed_at = datetime.now(timezone.utc)
            await db.commit()
