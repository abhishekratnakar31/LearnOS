import json
import pathlib

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.curriculum import (
    DifficultyLevel,
    Lesson,
    LessonSection,
    Module,
    SectionType,
    Subject,
    Topic,
    TopicPrerequisite,
)
from app.models.practice import (
    Assessment,
    AssessmentQuestion,
    Question,
    QuestionDifficulty,
    QuestionOption,
    QuestionType,
)

DATA_FILE = pathlib.Path(__file__).parent / "data" / "metadata_courses.json"

TOPIC_QUESTIONS: dict[str, list[dict]] = {
    "backend-introduction": [
        {
            "question_text": "Which statement best describes the primary responsibility of a backend server?",
            "difficulty": "easy",
            "explanation": "The backend handles business logic, data persistence, authentication, and API responses, while the frontend renders the user interface.",
            "options": [
                ("Processing business logic, database operations, and authentication", True),
                ("Rendering CSS animations directly in the browser DOM", False),
                ("Replacing the browser's JavaScript engine", False),
            ],
        },
        {
            "question_text": "Which HTTP status code range indicates a successful response?",
            "difficulty": "easy",
            "explanation": "2xx status codes (e.g., 200 OK, 201 Created) indicate that the client's request was successfully received and processed.",
            "options": [
                ("2xx (e.g., 200, 201)", True),
                ("4xx (e.g., 400, 404)", False),
                ("5xx (e.g., 500, 503)", False),
            ],
        },
    ],
    "nodejs-express-basics": [
        {
            "question_text": "What is Express.js primarily used for in a Node.js backend?",
            "difficulty": "easy",
            "explanation": "Express.js is a minimal, flexible web framework for Node.js that simplifies routing, middleware, and HTTP request/response handling.",
            "options": [
                ("Routing HTTP requests and composing middleware pipelines", True),
                ("Compiling TypeScript into WebAssembly", False),
                ("Managing browser localStorage", False),
            ],
        },
    ],
    "express-middleware": [
        {
            "question_text": "In Express.js, what must a middleware function call to pass control to the next middleware or route handler?",
            "difficulty": "easy",
            "explanation": "Calling next() hands execution to the subsequent middleware in the stack; omitting it leaves the request hanging unless a response is sent.",
            "options": [
                ("next()", True),
                ("continue()", False),
                ("res.forward()", False),
            ],
        },
    ],
    "event-loop-libuv-v8": [
        {
            "question_text": "Which library powers Node.js asynchronous I/O and the Event Loop?",
            "difficulty": "easy",
            "explanation": "libuv provides the event loop, thread pool for async file/DNS operations, and cross-platform non-blocking I/O.",
            "options": [
                ("libuv", True),
                ("Redux", False),
                ("Webpack", False),
            ],
        },
    ],
    "backend-authentication": [
        {
            "question_text": "Why should passwords never be stored in plaintext in a backend database?",
            "difficulty": "easy",
            "explanation": "One-way cryptographic hashing (like bcrypt or Argon2) ensures that even if the database is leaked, plaintext passwords are not exposed.",
            "options": [
                ("Database leaks would immediately expose user credentials", True),
                ("Plaintext passwords cannot be sent over JSON", False),
                ("Databases only accept hexadecimal strings", False),
            ],
        },
    ],
    "react-basics-jsx": [
        {
            "question_text": "What is JSX in React?",
            "difficulty": "easy",
            "explanation": "JSX (JavaScript XML) is a syntax extension that lets you write HTML-like markup inside JavaScript, compiled to React.createElement calls.",
            "options": [
                ("A syntax extension for JavaScript that describes UI markup", True),
                ("A backend database query language", False),
                ("A CSS preprocessor", False),
            ],
        },
    ],
    "react-lifting-state-up": [
        {
            "question_text": "When two sibling React components need to share and sync state, what is the recommended pattern?",
            "difficulty": "easy",
            "explanation": "Lifting state up moves the shared state to the closest common ancestor and passes state/setters down via props.",
            "options": [
                ("Lift the shared state to their closest common parent component", True),
                ("Duplicate the state in both children and poll with setInterval", False),
                ("Mutate window.location.hash on every keystroke", False),
            ],
        },
    ],
    "react-usememo-usecallback": [
        {
            "question_text": "What is the key difference between useMemo and useCallback in React?",
            "difficulty": "medium",
            "explanation": "useMemo memoizes the computed return value of a function, whereas useCallback memoizes the function reference itself.",
            "options": [
                ("useMemo caches a computed value; useCallback caches a function reference", True),
                ("useMemo runs only on unmount; useCallback runs on mount", False),
                ("useCallback replaces useState for all forms", False),
            ],
        },
    ],
}


async def _create_lessons_for_topic(db: AsyncSession, topic: Topic, t_data: dict) -> None:
    lessons_payload = t_data.get("lessons") or [
        {
            "title": t_data["name"],
            "estimated_minutes": t_data["estimated_minutes"],
            "position": 1,
            "sections": t_data.get("sections", []),
        }
    ]
    for l_data in lessons_payload:
        lesson = Lesson(
            topic_id=topic.id,
            title=l_data["title"],
            introduction="",
            learning_objectives=f"Master {l_data['title']} in {t_data['name']}.",
            estimated_minutes=l_data["estimated_minutes"],
            position=l_data["position"],
            is_published=True,
        )
        db.add(lesson)
        await db.flush()
        for sec in l_data.get("sections", []):
            db.add(
                LessonSection(
                    lesson_id=lesson.id,
                    title=sec["title"].replace("\x00", ""),
                    section_type=SectionType(sec["section_type"]),
                    content=sec["content"].replace("\x00", ""),
                    language=sec.get("language"),
                    position=sec["position"],
                )
            )


def _strip_nulls(obj):
    if isinstance(obj, str):
        return obj.replace("\x00", "")
    if isinstance(obj, list):
        return [_strip_nulls(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _strip_nulls(v) for k, v in obj.items()}
    return obj


async def seed_metadata_courses(db: AsyncSession) -> None:
    if not DATA_FILE.exists():
        return

    courses = _strip_nulls(json.loads(DATA_FILE.read_text(encoding="utf-8")))

    for subj_slug, modules_data in courses.items():
        subj_res = await db.execute(select(Subject).where(Subject.slug == subj_slug))
        subject = subj_res.scalar_one_or_none()
        if not subject:
            continue

        # If modules already exist, refresh each topic's sub-lessons cleanly
        existing_mod = await db.execute(select(Module).where(Module.subject_id == subject.id))
        if existing_mod.scalars().first():
            for mod_data in modules_data:
                for t_data in mod_data["topics"]:
                    t_res = await db.execute(
                        select(Topic)
                        .join(Module, Topic.module_id == Module.id)
                        .where(Module.subject_id == subject.id, Topic.slug == t_data["slug"])
                    )
                    existing_topic = t_res.scalar_one_or_none()
                    if not existing_topic:
                        continue
                    await db.execute(delete(Lesson).where(Lesson.topic_id == existing_topic.id))
                    await _create_lessons_for_topic(db, existing_topic, t_data)
            continue

        total_minutes = 0
        topic_by_slug: dict[str, Topic] = {}
        pending_prereqs: list[tuple[Topic, list[str]]] = []
        created_questions: list[Question] = []

        for mod_data in modules_data:
            mod = Module(
                subject_id=subject.id,
                name=mod_data["name"],
                description=mod_data["description"],
                position=mod_data["position"],
            )
            db.add(mod)
            await db.flush()

            for t_data in mod_data["topics"]:
                total_minutes += t_data["estimated_minutes"]
                topic = Topic(
                    module_id=mod.id,
                    name=t_data["name"],
                    slug=t_data["slug"],
                    description=f"Structured notes from {t_data['source_pdf']} — {t_data['intro_short']}",
                    difficulty=DifficultyLevel(t_data["difficulty"]),
                    estimated_minutes=t_data["estimated_minutes"],
                    position=t_data["position"],
                    is_published=True,
                )
                db.add(topic)
                await db.flush()
                topic_by_slug[topic.slug] = topic
                if t_data.get("prerequisites"):
                    pending_prereqs.append((topic, t_data["prerequisites"]))

                await _create_lessons_for_topic(db, topic, t_data)

                for q_spec in TOPIC_QUESTIONS.get(topic.slug, []):
                    q = Question(
                        topic_id=topic.id,
                        question_text=q_spec["question_text"],
                        question_type=QuestionType.MCQ,
                        difficulty=QuestionDifficulty(q_spec["difficulty"]),
                        explanation=q_spec["explanation"],
                        marks=2,
                        learning_objective=t_data["name"],
                        is_published=True,
                    )
                    db.add(q)
                    await db.flush()
                    for opt_text, is_corr in q_spec["options"]:
                        db.add(QuestionOption(question_id=q.id, option_text=opt_text, is_correct=is_corr))
                    created_questions.append(q)

        for topic, prereq_slugs in pending_prereqs:
            for p_slug in prereq_slugs:
                prereq_topic = topic_by_slug.get(p_slug)
                if prereq_topic:
                    db.add(TopicPrerequisite(topic_id=topic.id, prerequisite_topic_id=prereq_topic.id))

        subject.estimated_minutes = total_minutes
        if subj_slug == "backend":
            subject.description = "Node.js, Express, Event Loop, MongoDB, Mongoose, APIs, Caching, Auth & WebRTC."
        elif subj_slug == "frontend-react":
            subject.description = "React Core, JSX, Hooks, Redux, Routing, Lazy Loading, Performance & Tailwind CSS."

        if created_questions:
            assessment = Assessment(
                subject_id=subject.id,
                topic_id=None,
                title=f"{subject.name} Core Checkpoint",
                description=f"Checkpoint assessment covering key concepts in {subject.name}.",
                duration_minutes=15,
                total_marks=sum(q.marks for q in created_questions),
                is_published=True,
            )
            db.add(assessment)
            await db.flush()
            for idx, q in enumerate(created_questions):
                db.add(AssessmentQuestion(assessment_id=assessment.id, question_id=q.id, position=idx, marks=q.marks))

    await db.commit()
