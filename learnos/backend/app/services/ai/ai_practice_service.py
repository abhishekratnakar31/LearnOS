from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.curriculum import Lesson, Topic
from app.models.practice import (
    PracticeAttempt,
    Question,
    QuestionDifficulty,
    QuestionOption,
    QuestionType,
)
from app.services.ai.llm_provider import generate_json
from app.services.mastery_service import recalculate_topic_mastery


async def _get_published_topic_context(db: AsyncSession, topic_id: int) -> tuple[Topic, str]:
    res = await db.execute(
        select(Topic)
        .where(Topic.id == topic_id)
        .options(selectinload(Topic.lessons).selectinload(Lesson.sections))
    )
    topic = res.scalar_one_or_none()
    if not topic:
        raise ValueError("Topic not found")

    chunks = [
        f"## {sec.title}\n{sec.content}"
        for l in topic.lessons
        if l.is_published
        for sec in l.sections
    ]
    context = "\n\n".join(chunks).strip()[:16000]
    if not context:
        raise ValueError("No published lesson content available for this topic to ground questions.")
    return topic, context


async def generate_grounded_questions(
    db: AsyncSession,
    topic_id: int,
    question_type: QuestionType = QuestionType.MCQ,
    count: int = 3,
) -> list[Question]:
    topic, context = await _get_published_topic_context(db, topic_id)

    existing_res = await db.execute(
        select(Question.question_text).where(Question.topic_id == topic_id).order_by(Question.id.desc()).limit(15)
    )
    existing_texts = [row[0] for row in existing_res.all()]
    avoid_block = "\n".join(f"- {q}" for q in existing_texts) or "None yet."

    if question_type == QuestionType.THEORY:
        prompt = f"""You are an educational assessment author for LearnOS.
Generate {count} distinct open-ended THEORY / conceptual questions for the topic "{topic.name}" using ONLY the Lesson Content below.
Do NOT repeat or closely paraphrase any of these existing questions:
{avoid_block}

Return ONLY valid JSON:
{{
  "questions": [
    {{
      "question_text": "...",
      "difficulty": "easy" | "medium" | "hard",
      "model_answer": "concise 2-4 sentence ideal answer grounded in the lesson",
      "explanation": "key points expected in a correct answer",
      "source_quote": "exact short quote from the lesson content supporting this question"
    }}
  ]
}}

Lesson Content:
{context}
"""
    else:
        prompt = f"""You are an educational assessment author for LearnOS.
Generate {count} distinct multiple-choice questions (MCQs) for the topic "{topic.name}" using ONLY the Lesson Content below.
Do NOT repeat or closely paraphrase any of these existing questions:
{avoid_block}

Return ONLY valid JSON:
{{
  "questions": [
    {{
      "question_text": "...",
      "difficulty": "easy" | "medium" | "hard",
      "explanation": "why the correct answer is right based on the lesson",
      "source_quote": "exact short quote from the lesson content supporting this question",
      "options": [
        {{"option_text": "...", "is_correct": true}},
        {{"option_text": "...", "is_correct": false}},
        {{"option_text": "...", "is_correct": false}},
        {{"option_text": "...", "is_correct": false}}
      ]
    }}
  ]
}}

Lesson Content:
{context}
"""

    result = await generate_json(prompt, temperature=0.5)
    items = result.get("questions", [])
    created: list[Question] = []

    for item in items[:count]:
        diff_raw = str(item.get("difficulty", "medium")).lower()
        diff = QuestionDifficulty(diff_raw) if diff_raw in ("easy", "medium", "hard") else QuestionDifficulty.MEDIUM

        q = Question(
            topic_id=topic_id,
            question_text=item["question_text"],
            question_type=question_type,
            difficulty=diff,
            explanation=item.get("explanation", ""),
            marks=3 if question_type == QuestionType.THEORY else 2,
            learning_objective=topic.name,
            is_published=True,
            is_ai_generated=True,
            source_quote=item.get("source_quote"),
            model_answer=item.get("model_answer"),
        )
        db.add(q)
        await db.flush()

        if question_type == QuestionType.MCQ:
            opts = item.get("options", [])
            if not any(o.get("is_correct") for o in opts) and opts:
                opts[0]["is_correct"] = True
            for opt in opts:
                db.add(
                    QuestionOption(
                        question_id=q.id,
                        option_text=opt["option_text"],
                        is_correct=bool(opt.get("is_correct", False)),
                    )
                )
        created.append(q)

    await db.commit()
    loaded = await db.execute(
        select(Question)
        .where(Question.id.in_([q.id for q in created]))
        .options(selectinload(Question.options))
    )
    return list(loaded.scalars().all())


async def grade_theory_attempt(
    db: AsyncSession,
    user_id: int,
    question: Question,
    answer_text: str,
) -> tuple[PracticeAttempt, dict, float]:
    _, context = await _get_published_topic_context(db, question.topic_id)

    prompt = f"""You are a strict but helpful technical tutor grading a student's written answer using ONLY the Lesson Content below.

Question: {question.question_text}
Reference Model Answer: {question.model_answer or question.explanation}
Student's Answer: {answer_text}

Return ONLY valid JSON:
{{
  "verdict": "correct" | "partially_correct" | "incorrect",
  "score": number (0 to 100),
  "feedback": "clear explanation of what was right, what was wrong or missing, and how to improve based on the lesson",
  "model_answer": "concise ideal answer grounded in the lesson"
}}

Lesson Content:
{context}
"""
    graded = await generate_json(prompt, temperature=0.1)
    score = float(max(0.0, min(100.0, float(graded.get("score", 0)))))
    verdict = str(graded.get("verdict", "incorrect"))
    feedback = str(graded.get("feedback", ""))
    model_ans = str(graded.get("model_answer", question.model_answer or question.explanation))
    is_correct = score >= 60.0

    attempt = PracticeAttempt(
        user_id=user_id,
        question_id=question.id,
        selected_option_id=None,
        selected_answer=answer_text,
        is_correct=is_correct,
        ai_score=score,
        ai_feedback=feedback,
    )
    db.add(attempt)
    await db.flush()

    progress = await recalculate_topic_mastery(db, user_id, question.topic_id)
    await db.commit()
    await db.refresh(attempt)

    return attempt, {
        "verdict": verdict,
        "score": score,
        "feedback": feedback,
        "model_answer": model_ans,
    }, progress.mastery_score

