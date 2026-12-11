from datetime import datetime, timezone
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.practice import AssessmentAttempt, AssessmentQuestion, PracticeAttempt, Question
from app.models.progress import TopicProgress, TopicStatus

settings = get_settings()


async def recalculate_topic_mastery(db: AsyncSession, user_id: int, topic_id: int) -> TopicProgress:
    """
    Transparent, configurable mastery calculation:
    - Practice accuracy on this topic's questions (latest attempt per question or all attempts)
    - Assessment performance on assessments linked to this topic
    - Lesson completion does NOT grant mastery; it only sets completion_percentage = 100.
    - If mastery_score < MASTERY_REVISION_THRESHOLD after attempts, status becomes NEEDS_REVISION.
    """
    prog_res = await db.execute(
        select(TopicProgress).where(TopicProgress.user_id == user_id, TopicProgress.topic_id == topic_id)
    )
    progress = prog_res.scalar_one_or_none()
    if not progress:
        progress = TopicProgress(
            user_id=user_id,
            topic_id=topic_id,
            status=TopicStatus.IN_PROGRESS,
            completion_percentage=0.0,
            mastery_score=0.0,
            last_studied_at=datetime.now(timezone.utc),
        )
        db.add(progress)

    # Practice accuracy for this topic
    practice_res = await db.execute(
        select(
            func.count(PracticeAttempt.id),
            func.sum(case((PracticeAttempt.is_correct.is_(True), 1), else_=0)),
        )
        .join(Question, PracticeAttempt.question_id == Question.id)
        .where(PracticeAttempt.user_id == user_id, Question.topic_id == topic_id)
    )
    total_practice, correct_practice = practice_res.one()
    total_practice = total_practice or 0
    correct_practice = int(correct_practice or 0)

    # Assessment scores for assessments containing questions from this topic
    assess_res = await db.execute(
        select(AssessmentAttempt.score, AssessmentAttempt.max_score)
        .join(AssessmentQuestion, AssessmentAttempt.assessment_id == AssessmentQuestion.assessment_id)
        .join(Question, AssessmentQuestion.question_id == Question.id)
        .where(
            AssessmentAttempt.user_id == user_id,
            AssessmentAttempt.submitted_at.is_not(None),
            Question.topic_id == topic_id,
        )
        .distinct()
    )
    assess_rows = assess_res.all()

    scores: list[float] = []
    if total_practice > 0:
        scores.append((correct_practice / total_practice) * 100.0)
    for score, max_score in assess_rows:
        if max_score and max_score > 0:
            scores.append((score / max_score) * 100.0)

    if scores:
        mastery = round(sum(scores) / len(scores), 1)
        progress.mastery_score = mastery
        if mastery < settings.MASTERY_REVISION_THRESHOLD:
            progress.status = TopicStatus.NEEDS_REVISION
        elif progress.completion_percentage >= 100.0:
            progress.status = TopicStatus.COMPLETED
        else:
            progress.status = TopicStatus.IN_PROGRESS

    progress.last_studied_at = datetime.now(timezone.utc)
    await db.flush()
    return progress
