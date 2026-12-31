import asyncio
from datetime import datetime, timezone
import json
import logging
import re

from sqlalchemy import func, select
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
    scrape_urls_parallel,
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
    prompt = f"""You are a senior Computer Science & Software Engineering curriculum designer for LearnOS.
LearnOS ONLY supports Computer Science, Software Engineering, AI/ML, Data Engineering, Cybersecurity, Cloud/DevOps, Systems, and Math-for-CS domains.

First, check if "{domain}" is a Computer Science / Software Engineering / Technical CS topic.
- If NOT (for example: cooking, tea making, fitness, music, history, general hobbies), set "is_computer_science": false, "rejection_reason": "short helpful message", and "subtopics": [].
- If YES, set "is_computer_science": true and Suggest 6 to 8 major subtopics/tracks under "{domain}" ordered from foundational to advanced, AND list 2 to 3 specific child topics under each subtopic with descriptions.

Return ONLY valid JSON:
{{
  "is_computer_science": true,
  "rejection_reason": "",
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
    if res.get("is_computer_science") is False:
        raise ValueError(
            res.get("rejection_reason")
            or f'"{domain}" is not a Computer Science domain. Please enter a CS, programming, systems, or AI topic.'
        )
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
    try:
        plan = await generate_json(prompt, temperature=0.3)
    except Exception:
        # Deterministic fallback if OpenRouter free tier is temporarily rate-limited
        chunk = max(1, (len(selected_subtopics) + 2) // 3)
        fallback_mods = []
        for m_idx in range(0, len(selected_subtopics), chunk):
            part = selected_subtopics[m_idx : m_idx + chunk]
            fallback_mods.append(
                {
                    "name": f"{domain} — Module {len(fallback_mods) + 1}",
                    "description": f"Core concepts for {', '.join(part)}.",
                    "topics": [
                        {
                            "name": name,
                            "description": f"Learn {name} fundamentals and practical usage.",
                            "difficulty": "beginner" if m_idx == 0 else "intermediate",
                            "estimated_minutes": 25,
                            "prerequisite_names": [],
                        }
                        for name in part
                    ],
                }
            )
        plan = {
            "subject_name": f"{domain} Learning Path",
            "subject_description": f"Structured learning path covering {', '.join(selected_subtopics[:4])}.",
            "modules": fallback_mods,
        }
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


async def _prefetch_topic_sources(db: AsyncSession, domain: str, topic: Topic) -> dict:
    """Stage 1: Concurrently fetch APIs + scrape all candidate URLs in parallel."""
    mdn_res, gh_res, tavily_res, yt_res = await asyncio.gather(
        fetch_mdn_docs(f"{domain} {topic.name}"),
        fetch_github_official_docs(topic.slug, topic.name),
        fetch_tavily_resources(domain, topic.name),
        fetch_youtube_videos(domain, topic.name),
    )

    scrape_targets = tavily_res[:2] + mdn_res[:1]
    scraped_pairs = await scrape_urls_parallel(db, scrape_targets)
    scraped_chunks = [f"### Reference Excerpt\n{txt[:2500]}" for _, txt in scraped_pairs]

    external_context = "\n\n".join(
        scraped_chunks
        + [f"- {r['title']}: {r['description']}" for r in (gh_res + tavily_res + mdn_res)]
    )[:9000]

    return {
        "external_context": external_context,
        "all_resources": yt_res[:3] + (mdn_res + gh_res + tavily_res)[:4],
    }


async def _build_single_topic_content(
    db: AsyncSession,
    domain: str,
    topic: Topic,
    prefetched: dict | None = None,
) -> None:
    """Stage 2: Synthesize Concepts, Mermaid, Code, and MCQs from prefetched sources."""
    if prefetched is None:
        prefetched = await _prefetch_topic_sources(db, domain, topic)

    external_context = prefetched["external_context"]
    all_resources = prefetched["all_resources"]

    prompt = f"""You are a senior technical educator for LearnOS.
Write a detailed, comprehensive, well-structured lesson and practice MCQs that TEACH "{topic.name}" (in "{domain}") from fundamentals to modern best practices, grounded in the reference material below.

Strict teaching & formatting rules:
- Teach the topic directly in your own clear, authoritative voice. NEVER copy-paste blog intros, author bios, or "[Title]:" prefixes.
- Organize the 3–4 concepts in a logical start-to-latest progression:
  1. Foundations & Why It Matters
  2. Core Architecture / How It Works
  3. Practical Implementation & Examples
  4. Modern / Advanced Patterns & Pitfalls
- Make each concept detailed (200–350 words) using `###` subheadings, bullet points, **bold** key terms, and concrete examples.
- Always include a valid Mermaid diagram (`flowchart TD` or `sequenceDiagram`) illustrating the workflow/architecture.

Return ONLY valid JSON:
{{
  "concepts": [
    {{
      "title": "Short Concept Title",
      "markdown": "### Subheading\\n\\nClear explanation with bullet points and examples."
    }}
  ],
  "mermaid_diagram": "valid Mermaid diagram (flowchart TD or sequenceDiagram) without ```mermaid fences; wrap node labels in double quotes like A[\"Label\"] and avoid [] or () inside |edge labels|",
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
    synth: dict | None = None
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            synth = await generate_json(prompt, temperature=0.3)
            break
        except Exception as exc:
            last_exc = exc
            if attempt == 0:
                await asyncio.sleep(2.0)

    if synth is None:
        logging.getLogger(__name__).warning("Topic synthesis fallback for %s: %s", topic.name, last_exc)
        synth = {
            "concepts": [
                {
                    "title": f"{topic.name} — Core Overview",
                    "markdown": (
                        f"### Overview\n\n"
                        f"{topic.description or f'Structured study guide for **{topic.name}** in **{domain}**.'}\n\n"
                        f"### Key Focus Areas\n\n"
                        f"- Core concepts and terminology in **{topic.name}**\n"
                        f"- Practical workflows, tooling, and real-world usage\n"
                        f"- Best practices and common pitfalls\n\n"
                        f"> **Tip:** Click **Synthesize Clean Lesson** above to regenerate full AI explanations once your LLM quota is ready, or explore the attached videos and references below."
                    ),
                }
            ],
            "mermaid_diagram": "",
            "code_example": {"language": "text", "code": ""},
            "mcqs": [],
        }
    await _persist_synthesized_topic_content(db, topic, synth, all_resources, add_mcqs=True)


async def _persist_synthesized_topic_content(
    db: AsyncSession,
    topic: Topic,
    synth: dict,
    all_resources: list[dict],
    add_mcqs: bool = True,
) -> None:
    """Persist synthesized concepts, Mermaid diagram, resources, code lesson, and MCQs."""
    concepts = synth.get("concepts", [])[:4]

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
            for r in all_resources[:7]:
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

    if add_mcqs:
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
    """
    2-Stage Pipelined Builder:
    - Builds Topic 1 immediately so the student can start studying right away.
    - Stage 1: Prefetches & scrapes remaining topics concurrently (Semaphore(6)).
    - Stage 2: Synthesizes remaining topics concurrently (Semaphore(3)).
    """
    if not topic_ids:
        return

    logger = logging.getLogger(__name__)
    scrape_sem = asyncio.Semaphore(6)
    llm_sem = asyncio.Semaphore(2)
    progress_lock = asyncio.Lock()

    async def mark_progress(delta: int = 1) -> None:
        async with progress_lock:
            async with db_factory() as db:
                job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
                if job:
                    job.completed_topics = min(job.total_topics, job.completed_topics + delta)
                    await db.commit()

    try:
        # Build Topic 1 first for instant start
        first_id, rest_ids = topic_ids[0], topic_ids[1:]
        async with db_factory() as db:
            first_topic = (await db.execute(select(Topic).where(Topic.id == first_id))).scalar_one_or_none()
            if first_topic:
                try:
                    await _build_single_topic_content(db, domain, first_topic)
                    logger.info("Built Topic 1/%d: %s", len(topic_ids), first_topic.name)
                except Exception as exc:
                    logger.warning("Topic 1 fallback/error: %s", exc)
                    await db.rollback()
        await mark_progress(1)

        if rest_ids:
            # Stage 1: Concurrent Scrape Prefetch (Semaphore(6))
            async def prefetch_one(tid: int) -> tuple[int, dict | None]:
                async with scrape_sem:
                    async with db_factory() as db:
                        topic = (await db.execute(select(Topic).where(Topic.id == tid))).scalar_one_or_none()
                        if not topic:
                            return tid, None
                        try:
                            data = await _prefetch_topic_sources(db, domain, topic)
                            await db.commit()
                            return tid, data
                        except Exception as exc:
                            logger.warning("Prefetch error for topic %d: %s", tid, exc)
                            await db.rollback()
                            return tid, None

            prefetched_list = await asyncio.gather(*[prefetch_one(tid) for tid in rest_ids])
            prefetched_map = dict(prefetched_list)

            # Stage 2: Concurrent LLM Synthesis (Semaphore(3))
            async def synth_one(tid: int) -> None:
                async with llm_sem:
                    async with db_factory() as db:
                        topic = (await db.execute(select(Topic).where(Topic.id == tid))).scalar_one_or_none()
                        if topic:
                            try:
                                await _build_single_topic_content(db, domain, topic, prefetched_map.get(tid))
                                logger.info("Built topic %s", topic.name)
                            except Exception as exc:
                                logger.warning("Synthesis error for topic %d: %s", tid, exc)
                                await db.rollback()
                    await mark_progress(1)

            await asyncio.gather(*[synth_one(tid) for tid in rest_ids])

        async with db_factory() as db:
            job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
            if job:
                try:
                    await organize_subject_semantically(db, job.subject_id)
                except Exception as org_exc:
                    logger.warning("Auto semantic organize skipped for subject %d: %s", job.subject_id, org_exc)
                    await db.rollback()
                    job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
                if job:
                    job.status = "completed"
                    job.completed_at = datetime.now(timezone.utc)
                    await db.commit()
    except Exception as exc:
        async with db_factory() as db:
            job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
            if job:
                job.status = "failed"
                job.error_message = str(exc)[:500]
                job.completed_at = datetime.now(timezone.utc)
                await db.commit()


async def organize_subject_semantically(db: AsyncSession, subject_id: int) -> None:
    """
    Re-group and re-order a subject's existing DB topics into semantic,
    beginner-to-advanced Modules without deleting lessons, questions, or user progress.
    """
    subj = (await db.execute(select(Subject).where(Subject.id == subject_id))).scalar_one_or_none()
    if not subj:
        raise ValueError("Subject not found")

    topics_res = await db.execute(
        select(Topic)
        .join(Module, Topic.module_id == Module.id)
        .where(Module.subject_id == subject_id)
        .order_by(Module.position, Topic.position)
    )
    topics = topics_res.scalars().all()
    if not topics:
        return

    topic_map = {t.id: t for t in topics}
    catalog_lines = "\n".join(
        f"- id={t.id} | name={t.name} | desc={t.description[:120]}" for t in topics
    )

    prompt = f"""You are a senior curriculum architect for LearnOS.
Re-organize ALL topics below for the subject "{subj.name}" into logical, semantic modules ordered from foundational (beginner) to advanced.
Every single topic id MUST appear in exactly one module.

Return ONLY valid JSON:
{{
  "modules": [
    {{
      "name": "Semantic Module Name (e.g. Foundations & Math)",
      "description": "1-sentence description",
      "topic_ids": [1, 2, 3]
    }}
  ]
}}

Topics:
{catalog_lines}
"""
    plan = await generate_json(prompt, temperature=0.2)
    planned_modules = plan.get("modules", [])
    if not planned_modules:
        return

    # Create new semantic modules, move topics into them, then remove empty old modules
    old_mod_res = await db.execute(select(Module).where(Module.subject_id == subject_id))
    old_modules = old_mod_res.scalars().all()

    assigned_ids: set[int] = set()
    new_modules: list[Module] = []
    for m_idx, m_data in enumerate(planned_modules, start=1):
        t_ids = [int(tid) for tid in m_data.get("topic_ids", []) if int(tid) in topic_map and int(tid) not in assigned_ids]
        if not t_ids:
            continue
        new_mod = Module(
            subject_id=subject_id,
            name=str(m_data.get("name", f"Module {m_idx}"))[:160],
            description=str(m_data.get("description", "")),
            position=m_idx,
        )
        db.add(new_mod)
        await db.flush()
        new_modules.append(new_mod)
        for pos, tid in enumerate(t_ids, start=1):
            topic_map[tid].module_id = new_mod.id
            topic_map[tid].position = pos
            assigned_ids.add(tid)

    # Any topic missed by LLM goes into the last module (or a fallback module)
    remaining = [t for t in topics if t.id not in assigned_ids]
    if remaining:
        target_mod = new_modules[-1] if new_modules else Module(
            subject_id=subject_id, name=f"{subj.name} — Additional Topics", description="", position=len(new_modules) + 1
        )
        if target_mod not in new_modules:
            db.add(target_mod)
            await db.flush()
        for idx, t in enumerate(remaining, start=1):
            t.module_id = target_mod.id
            t.position = 100 + idx

    await db.flush()
    for old_m in old_modules:
        await db.delete(old_m)
    await db.commit()


async def synthesize_topic_from_notes_and_sources(
    db: AsyncSession,
    topic_id: int,
    prefetched: dict | None = None,
) -> Topic:
    """
    Understand raw extracted PDF/notes + scraped web/docs for a topic and rewrite it
    into clean, original, bite-sized educational concepts, diagrams, code, and MCQs.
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

    domain = topic.module.subject.name if topic.module and topic.module.subject else "Computer Science"

    raw_notes_parts: list[str] = []
    for l in sorted(topic.lessons, key=lambda x: x.position):
        for s in sorted(l.sections, key=lambda x: x.position):
            cleaned = (s.content or "").replace("*(continued in next section)*", "").strip()
            if cleaned:
                raw_notes_parts.append(cleaned)
    raw_notes = "\n\n".join(raw_notes_parts)[:4500]

    if prefetched is None:
        prefetched = await _prefetch_topic_sources(db, domain, topic)

    external_context = prefetched["external_context"]
    all_resources = prefetched["all_resources"]

    prompt = f"""You are a senior technical educator for LearnOS.
A student's notes for the topic "{topic.name}" in "{domain}" were extracted from raw PDF slides/documents.
DO NOT copy-paste raw slide text, headers, author names, dates, or "(continued in next section)".
Instead, UNDERSTAND the concepts in the raw notes and retrieved documentation, and write YOUR OWN clean, original, well-structured, beginner-to-intermediate educational content.

Return ONLY valid JSON:
{{
  "clean_topic_title": "Clean, complete topic title (fix if '{topic.name}' looks truncated like 'What are' or 'NORMALIZATION IN')",
  "clean_topic_description": "Concise 1-2 sentence summary of what the student will learn",
  "concepts": [
    {{
      "title": "Short Subtopic Title (e.g. Tokenization & Embeddings)",
      "markdown": "Clear, original Markdown explanation with headings, bullet points, KaTeX math ($...$) if relevant, and concrete examples"
    }}
  ],
  "mermaid_diagram": "valid Mermaid diagram (flowchart TD or sequenceDiagram) without ```mermaid fences; wrap node labels in double quotes like A[\"Label\"] and avoid [] or () inside |edge labels|",
  "code_example": {{
    "language": "python",
    "code": "practical code snippet if applicable, else empty string"
  }},
  "mcqs": [
    {{
      "question_text": "...",
      "difficulty": "easy" | "medium",
      "explanation": "...",
      "source_quote": "short quote from the concept",
      "options": [
        {{"option_text": "...", "is_correct": true}},
        {{"option_text": "...", "is_correct": false}},
        {{"option_text": "...", "is_correct": false}}
      ]
    }}
  ]
}}

Raw Extracted Notes (understand the concepts, do not copy formatting/headers verbatim):
{raw_notes or "No raw notes; use official documentation."}

Retrieved External Documentation:
{external_context or "Use standard official documentation principles for this topic."}
"""
    synth = await generate_json(prompt, temperature=0.3)

    clean_title = str(synth.get("clean_topic_title", "")).strip()
    if clean_title and len(clean_title) >= 4:
        topic.name = clean_title[:180]
    clean_desc = str(synth.get("clean_topic_description", "")).strip()
    if clean_desc:
        topic.description = clean_desc

    # Replace old raw personal_notes or fallback lessons now that synthesis succeeded
    for old_lesson in list(topic.lessons):
        if old_lesson.source_origin == "personal_notes" or "Retrieved Study Notes" in old_lesson.title:
            await db.delete(old_lesson)
    await db.flush()

    q_count = (
        await db.execute(select(func.count(Question.id)).where(Question.topic_id == topic.id))
    ).scalar_one()

    await _persist_synthesized_topic_content(
        db,
        topic,
        synth,
        all_resources,
        add_mcqs=(q_count < 3),
    )
    return topic


async def create_subject_rewrite_job(db: AsyncSession, subject_id: int) -> tuple[IngestionJob, list[int]]:
    """Create a background job to rewrite raw personal_notes topics in a subject into clean AI-synthesized lessons."""
    subj = (await db.execute(select(Subject).where(Subject.id == subject_id))).scalar_one_or_none()
    if not subj:
        raise ValueError("Subject not found")

    res = await db.execute(
        select(Topic)
        .join(Module, Topic.module_id == Module.id)
        .where(Module.subject_id == subject_id)
        .options(selectinload(Topic.lessons))
        .order_by(Module.position, Topic.position)
    )
    all_topics = res.scalars().all()
    target_ids = [
        t.id
        for t in all_topics
        if not t.lessons
        or any(
            l.source_origin == "personal_notes" or "Retrieved Study Notes" in l.title
            for l in t.lessons
        )
    ]
    if not target_ids:
        target_ids = [t.id for t in all_topics]

    job = IngestionJob(
        subject_id=subject_id,
        status="running" if target_ids else "completed",
        total_topics=len(target_ids),
        completed_topics=0,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return job, target_ids


async def run_subject_rewrite_job(db_factory, job_id: int, subject_id: int, topic_ids: list[int]) -> None:
    """2-stage pipelined rewrite job: Semaphore(6) prefetch + Semaphore(3) LLM synthesis."""
    if not topic_ids:
        return
    logger = logging.getLogger(__name__)
    scrape_sem = asyncio.Semaphore(6)
    llm_sem = asyncio.Semaphore(2)
    progress_lock = asyncio.Lock()

    async def mark_progress(delta: int = 1) -> None:
        async with progress_lock:
            async with db_factory() as db:
                job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
                if job:
                    job.completed_topics = min(job.total_topics, job.completed_topics + delta)
                    await db.commit()

    try:
        async with db_factory() as db:
            subj = (await db.execute(select(Subject).where(Subject.id == subject_id))).scalar_one_or_none()
            domain = subj.name if subj else "Computer Science"

        async def prefetch_one(tid: int) -> tuple[int, dict | None]:
            async with scrape_sem:
                async with db_factory() as db:
                    topic = (await db.execute(select(Topic).where(Topic.id == tid))).scalar_one_or_none()
                    if not topic:
                        return tid, None
                    try:
                        data = await _prefetch_topic_sources(db, domain, topic)
                        await db.commit()
                        return tid, data
                    except Exception as exc:
                        logger.warning("Rewrite prefetch error for topic %d: %s", tid, exc)
                        await db.rollback()
                        return tid, None

        prefetched_map = dict(await asyncio.gather(*[prefetch_one(tid) for tid in topic_ids]))

        async def synth_one(tid: int) -> None:
            async with llm_sem:
                async with db_factory() as db:
                    try:
                        await synthesize_topic_from_notes_and_sources(db, tid, prefetched_map.get(tid))
                    except Exception as exc:
                        logger.warning("Rewrite synthesis error for topic %d: %s", tid, exc)
                        await db.rollback()
                await mark_progress(1)

        await asyncio.gather(*[synth_one(tid) for tid in topic_ids])

        async with db_factory() as db:
            job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
            if job:
                try:
                    await organize_subject_semantically(db, job.subject_id)
                except Exception as org_exc:
                    logger.warning("Auto semantic organize skipped for subject %d: %s", job.subject_id, org_exc)
                    await db.rollback()
                    job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
                if job:
                    job.status = "completed"
                    job.completed_at = datetime.now(timezone.utc)
                    await db.commit()
    except Exception as exc:
        async with db_factory() as db:
            job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
            if job:
                job.status = "failed"
                job.error_message = str(exc)[:500]
                job.completed_at = datetime.now(timezone.utc)
                await db.commit()

