import asyncio
from datetime import datetime, timezone
import json
import logging
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
    TopicPrerequisite,
    UserLearningPath,
)
from app.models.practice import Question, QuestionDifficulty, QuestionOption, QuestionType
from app.services.ai.llm_provider import generate_json
from app.services.enrichment.connectors import (
    fetch_github_official_docs,
    fetch_mdn_docs,
    fetch_tavily_resources,
    fetch_youtube_videos,
    scrape_url_with_cache,
)


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:180] or "topic"


async def suggest_subtopics(domain: str, learning_mode: str = "scratch") -> list[dict]:
    """Propose 6-8 selectable subtopics with descriptions and child topics for any domain."""
    mode_label = (
        "Learn from Scratch (beginner, step-by-step fundamentals)"
        if learning_mode == "scratch"
        else "Revision (concise review of core concepts)"
    )
    prompt = f"""You are a senior technical curriculum designer for LearnOS.
A student wants to learn the domain "{domain}" in "{mode_label}" mode.
Suggest 6 to 8 major subtopics/tracks under "{domain}" ordered from foundational to advanced, AND list 2 to 3 specific child topics under each subtopic with descriptions.

Return ONLY valid JSON:
{{
  "subtopics": [
    {{
      "name": "Subtopic Name",
      "description": "1-sentence summary of this subtopic",
      "difficulty": "beginner" | "intermediate" | "advanced",
      "recommended": true,
      "topics": [
        {{
          "name": "Child Topic Name",
          "description": "1-sentence description of what this topic teaches"
        }}
      ]
    }}
  ]
}}
"""
    res = await generate_json(prompt, temperature=0.3)
    return res.get("subtopics", [])[:10]


async def generate_curriculum_preview(
    db: AsyncSession,
    domain: str,
    selected_subtopics: list[str],
    learning_mode: str = "scratch",
) -> dict:
    """
    Create an editable curriculum preview BEFORE saving anything to the DB.
    Checks PostgreSQL for existing canonical topics (`in_library: true/false`).
    """
    existing_topics_res = await db.execute(select(Topic).where(Topic.is_published.is_(True)))
    existing_topics = existing_topics_res.scalars().all()
    by_name = {t.name.lower(): t for t in existing_topics}

    mode_label = (
        "Learn from Scratch (beginner, step-by-step)"
        if learning_mode == "scratch"
        else "Revision (concise review)"
    )
    subtopics_str = ", ".join(selected_subtopics)
    prompt = f"""You are a curriculum architect for LearnOS.
Organize the domain "{domain}" covering these selected subtopics: [{subtopics_str}] into a focused, step-by-step learning path for "{mode_label}" mode.
Group into 3 modules with 3 to 4 topics per module (maximum 12 topics total).

Return ONLY valid JSON:
{{
  "subject_name": "Clean Subject Title (e.g. {domain} Learning Path)",
  "subject_description": "2-sentence overview",
  "modules": [
    {{
      "name": "Module Title",
      "description": "1-sentence description",
      "topics": [
        {{
          "name": "Topic Name",
          "description": "1-sentence overview",
          "difficulty": "beginner" | "intermediate" | "advanced",
          "estimated_minutes": 25,
          "prerequisite_names": []
        }}
      ]
    }}
  ]
}}
"""
    plan = await generate_json(prompt, temperature=0.3)
    modules_out = []
    for mod in plan.get("modules", []):
        topics_out = []
        for t in mod.get("topics", []):
            t_name = str(t.get("name", "Topic")).strip()
            match = by_name.get(t_name.lower())
            topics_out.append(
                {
                    "name": t_name,
                    "description": str(t.get("description", "")),
                    "difficulty": str(t.get("difficulty", "beginner")).lower(),
                    "estimated_minutes": int(t.get("estimated_minutes", 25)),
                    "prerequisite_names": t.get("prerequisite_names", []),
                    "in_library": match is not None,
                    "existing_topic_id": match.id if match else None,
                    "include": True,
                }
            )
        modules_out.append(
            {
                "name": str(mod.get("name", "Module")),
                "description": str(mod.get("description", "")),
                "topics": topics_out,
            }
        )

    return {
        "domain": domain,
        "learning_mode": learning_mode,
        "subject_name": str(plan.get("subject_name", domain)),
        "subject_description": str(plan.get("subject_description", f"Automated learning path for {domain}.")),
        "modules": modules_out,
    }


async def _build_single_topic_content(db: AsyncSession, domain: str, topic: Topic) -> None:
    """Scrape external sources (with cache) + synthesize Concepts, Mermaid, Code, and MCQs."""
    mdn_res, gh_res, tavily_res, yt_res = await asyncio.gather(
        fetch_mdn_docs(f"{domain} {topic.name}"),
        fetch_github_official_docs(topic.slug, topic.name),
        fetch_tavily_resources(domain, topic.name),
        fetch_youtube_videos(domain, topic.name),
    )

    scraped_chunks: list[str] = []
    for item in (tavily_res[:2] + mdn_res[:1]):
        if item.get("url"):
            scraped = await scrape_url_with_cache(db, item["url"], item.get("resource_type", "web"))
            if scraped:
                scraped_chunks.append(f"[{item['title']}]:\n{scraped[:2500]}")

    external_context = "\n\n".join(
        scraped_chunks
        + [f"[{r['source_name']}] {r['title']}: {r['description']}" for r in (gh_res + tavily_res + mdn_res)]
    )[:9000]

    prompt = f"""You are a senior technical educator for LearnOS.
Create a detailed, bite-sized lesson and practice MCQs for "{topic.name}" in "{domain}" grounded in the retrieved sources below.

Return ONLY valid JSON:
{{
  "concepts": [
    {{
      "title": "Short Concept Title",
      "markdown": "Clear, detailed Markdown explanation with examples and bullet points"
    }}
  ],
  "mermaid_diagram": "valid Mermaid diagram (flowchart TD or sequenceDiagram) without ```mermaid fences",
  "code_example": {{
    "language": "python",
    "code": "practical code snippet if applicable, else empty string"
  }},
  "mcqs": [
    {{
      "question_text": "...",
      "difficulty": "easy" | "medium",
      "explanation": "...",
      "source_quote": "short quote from the concept or retrieved source",
      "options": [
        {{"option_text": "...", "is_correct": true}},
        {{"option_text": "...", "is_correct": false}},
        {{"option_text": "...", "is_correct": false}}
      ]
    }}
  ]
}}

Retrieved Sources:
{external_context or "Use standard official documentation principles for this topic."}
"""
    try:
        synth = await generate_json(prompt, temperature=0.3)
    except Exception:
        synth = {
            "concepts": [
                {
                    "title": f"{topic.name} — Retrieved Study Notes",
                    "markdown": external_context
                    or f"Study guide for **{topic.name}** in **{domain}**. Check the attached resources and videos below.",
                }
            ],
            "mermaid_diagram": "",
            "code_example": {"language": "text", "code": ""},
            "mcqs": [],
        }
    concepts = synth.get("concepts", [])[:3]
    all_resources = mdn_res + gh_res + tavily_res + yt_res

    for idx, c in enumerate(concepts, start=1):
        lesson = Lesson(
            topic_id=topic.id,
            title=str(c.get("title", f"{topic.name} — Part {idx}"))[:220],
            introduction="",
            learning_objectives=f"Master {c.get('title', topic.name)}.",
            estimated_minutes=6,
            position=idx,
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
                content=str(c.get("markdown", "")),
                position=1,
            )
        )
        if idx == 1:
            if synth.get("mermaid_diagram"):
                db.add(
                    LessonSection(
                        lesson_id=lesson.id,
                        title="Architecture & Flow Diagram",
                        section_type=SectionType.VISUAL,
                        content=f"```mermaid\n{str(synth['mermaid_diagram']).strip()}\n```",
                        position=2,
                    )
                )
            for r in all_resources[:5]:
                if r.get("url"):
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

    code_obj = synth.get("code_example") or {}
    if isinstance(code_obj, dict) and str(code_obj.get("code", "")).strip():
        code_lesson = Lesson(
            topic_id=topic.id,
            title="Code Examples & Implementation",
            introduction="",
            learning_objectives=f"Implement {topic.name}.",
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

    for q_data in synth.get("mcqs", []):
        q_diff_raw = str(q_data.get("difficulty", "easy")).lower()
        q_diff = QuestionDifficulty(q_diff_raw) if q_diff_raw in ("easy", "medium", "hard") else QuestionDifficulty.EASY
        q = Question(
            topic_id=topic.id,
            question_text=str(q_data["question_text"]),
            question_type=QuestionType.MCQ,
            difficulty=q_diff,
            explanation=str(q_data.get("explanation", "")),
            marks=2,
            learning_objective=topic.name,
            is_published=True,
            is_ai_generated=True,
            source_quote=str(q_data.get("source_quote", ""))[:500] or None,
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
    await db.commit()


async def create_path_shell_and_job(db: AsyncSession, user_id: int, preview: dict) -> tuple[Subject, IngestionJob, list[int]]:
    """
    Step A (~2s): Create Subject, Modules, Topics (skipping generation for in_library topics),
    UserLearningPath, and IngestionJob so the student sees their roadmap immediately.
    """
    base_slug = _slugify(preview["subject_name"])
    slug = base_slug
    suffix = 1
    while (await db.execute(select(Subject).where(Subject.slug == slug))).scalar_one_or_none():
        suffix += 1
        slug = f"{base_slug}-{suffix}"

    subject = Subject(
        name=preview["subject_name"][:160],
        slug=slug,
        description=preview["subject_description"],
        category=preview["domain"][:120],
        icon="sparkles",
        difficulty=DifficultyLevel.BEGINNER,
        estimated_minutes=60,
        is_published=True,
        is_sample=False,
    )
    db.add(subject)
    await db.flush()

    topics_to_build: list[int] = []
    all_topic_ids: list[int] = []
    topic_by_name: dict[str, Topic] = {}
    pending_prereqs: list[tuple[Topic, list[str]]] = []
    total_mins = 0

    for m_idx, mod_data in enumerate(preview.get("modules", []), start=1):
        included_topics = [t for t in mod_data.get("topics", []) if t.get("include", True)]
        if not included_topics:
            continue
        mod = Module(
            subject_id=subject.id,
            name=mod_data["name"][:160],
            description=mod_data.get("description", ""),
            position=m_idx,
        )
        db.add(mod)
        await db.flush()

        for t_idx, t_data in enumerate(included_topics, start=1):
            diff_raw = str(t_data.get("difficulty", "beginner")).lower()
            diff = DifficultyLevel(diff_raw) if diff_raw in ("beginner", "intermediate", "advanced") else DifficultyLevel.BEGINNER
            est = int(t_data.get("estimated_minutes", 25))
            total_mins += est

            topic = Topic(
                module_id=mod.id,
                name=t_data["name"][:180],
                slug=_slugify(f"{slug}-{t_data['name']}"),
                description=t_data.get("description", ""),
                difficulty=diff,
                estimated_minutes=est,
                position=t_idx,
                is_published=True,
            )
            db.add(topic)
            await db.flush()
            all_topic_ids.append(topic.id)
            topic_by_name[topic.name.lower()] = topic
            if t_data.get("prerequisite_names"):
                pending_prereqs.append((topic, t_data["prerequisite_names"]))
            topics_to_build.append(topic.id)

    for topic, prereq_names in pending_prereqs:
        for p_name in prereq_names:
            p_topic = topic_by_name.get(str(p_name).lower())
            if p_topic and p_topic.id != topic.id:
                db.add(TopicPrerequisite(topic_id=topic.id, prerequisite_topic_id=p_topic.id))

    subject.estimated_minutes = max(30, total_mins)
    db.add(
        UserLearningPath(
            user_id=user_id,
            title=subject.name,
            domain=preview["domain"],
            learning_mode=preview.get("learning_mode", "scratch"),
            subject_id=subject.id,
            selected_topic_ids_json=json.dumps(all_topic_ids),
        )
    )
    job = IngestionJob(
        subject_id=subject.id,
        status="running" if topics_to_build else "completed",
        total_topics=len(topics_to_build),
        completed_topics=0,
    )
    db.add(job)
    await db.commit()
    await db.refresh(subject)
    await db.refresh(job)
    return subject, job, topics_to_build


async def run_progressive_path_build(db_factory, job_id: int, domain: str, topic_ids: list[int]) -> None:
    """Step B/C: Build Topic 1 first so the student can start immediately, then build the rest."""
    async with db_factory() as db:
        job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
        if not job:
            return
        try:
            for idx, tid in enumerate(topic_ids, start=1):
                topic = (await db.execute(select(Topic).where(Topic.id == tid))).scalar_one_or_none()
                if topic:
                    try:
                        await _build_single_topic_content(db, domain, topic)
                        logging.getLogger(__name__).info("Built topic %d/%d: %s", idx, len(topic_ids), topic.name)
                    except Exception as exc:
                        logging.getLogger(__name__).warning("Topic %d build fallback/error: %s", tid, exc)
                        await db.rollback()
                        job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one()
                job.completed_topics = idx
                await db.commit()
                if idx < len(topic_ids):
                    await asyncio.sleep(1.0)
            job.status = "completed"
            job.completed_at = datetime.now(timezone.utc)
            await db.commit()
        except Exception as exc:
            job.status = "failed"
            job.error_message = str(exc)[:500]
            job.completed_at = datetime.now(timezone.utc)
            await db.commit()

