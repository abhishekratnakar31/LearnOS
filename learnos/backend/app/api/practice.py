from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.models.curriculum import Topic
from app.models.practice import PracticeAttempt, Question, QuestionDifficulty, QuestionOption
from app.models.user import User, UserRole
from app.schemas.practice import (
    GenerateQuestionsRequest,
    PracticeAttemptCreate,
    PracticeAttemptResultOut,
    PracticeHistoryItemOut,
    QuestionAdminOut,
    QuestionCreate,
    QuestionPublicOut,
    TheoryAttemptCreate,
    TheoryAttemptResultOut,
)
from app.services.ai.ai_practice_service import (
    generate_grounded_questions,
    grade_theory_attempt,
)
from app.services.mastery_service import recalculate_topic_mastery

router = APIRouter(tags=["Practice"])


@router.get("/topics/{topic_id}/questions", response_model=list[QuestionPublicOut])
async def list_topic_questions(
    topic_id: int,
    difficulty: QuestionDifficulty | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(Question)
        .where(Question.topic_id == topic_id)
        .options(selectinload(Question.options))
        .order_by(Question.id)
    )
    if current_user.role != UserRole.ADMIN:
        stmt = stmt.where(Question.is_published.is_(True))
    if difficulty:
        stmt = stmt.where(Question.difficulty == difficulty)
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("/questions", response_model=QuestionAdminOut, status_code=status.HTTP_201_CREATED)
async def create_question(
    payload: QuestionCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    topic_res = await db.execute(select(Topic).where(Topic.id == payload.topic_id))
    if not topic_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    if not any(opt.is_correct for opt in payload.options):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one option must be marked as correct",
        )

    question = Question(
        topic_id=payload.topic_id,
        question_text=payload.question_text,
        question_type=payload.question_type,
        difficulty=payload.difficulty,
        explanation=payload.explanation,
        marks=payload.marks,
        learning_objective=payload.learning_objective,
        is_published=payload.is_published,
    )
    db.add(question)
    await db.flush()

    for opt in payload.options:
        db.add(QuestionOption(question_id=question.id, option_text=opt.option_text, is_correct=opt.is_correct))

    await db.commit()
    res = await db.execute(select(Question).where(Question.id == question.id).options(selectinload(Question.options)))
    return res.scalar_one()


@router.post("/questions/{question_id}/attempt", response_model=PracticeAttemptResultOut)
async def submit_practice_attempt(
    question_id: int,
    payload: PracticeAttemptCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(Question).where(Question.id == question_id).options(selectinload(Question.options))
    )
    question = res.scalar_one_or_none()
    if not question or (not question.is_published and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found")

    selected_opt = next((o for o in question.options if o.id == payload.selected_option_id), None)
    if not selected_opt:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid option for this question")

    correct_opt = next((o for o in question.options if o.is_correct), None)
    is_correct = bool(selected_opt.is_correct)

    attempt = PracticeAttempt(
        user_id=current_user.id,
        question_id=question.id,
        selected_option_id=selected_opt.id,
        selected_answer=selected_opt.option_text,
        is_correct=is_correct,
    )
    db.add(attempt)
    await db.flush()

    progress = await recalculate_topic_mastery(db, current_user.id, question.topic_id)
    await db.commit()
    await db.refresh(attempt)

    return PracticeAttemptResultOut(
        id=attempt.id,
        question_id=question.id,
        selected_option_id=attempt.selected_option_id,
        correct_option_id=correct_opt.id if correct_opt else None,
        is_correct=is_correct,
        explanation=question.explanation,
        attempted_at=attempt.attempted_at,
        updated_mastery_score=progress.mastery_score,
    )


@router.get("/practice/history", response_model=list[PracticeHistoryItemOut])
async def get_practice_history(
    limit: int = Query(default=50, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(PracticeAttempt)
        .where(PracticeAttempt.user_id == current_user.id)
        .options(selectinload(PracticeAttempt.question))
        .order_by(PracticeAttempt.attempted_at.desc())
        .limit(limit)
    )
    attempts = res.scalars().all()
    return [
        PracticeHistoryItemOut(
            id=a.id,
            question_id=a.question_id,
            question_text=a.question.question_text if a.question else "",
            topic_id=a.question.topic_id if a.question else 0,
            is_correct=a.is_correct,
            attempted_at=a.attempted_at,
        )
        for a in attempts
    ]


@router.post("/topics/{topic_id}/questions/generate", response_model=list[QuestionPublicOut])
async def generate_ai_questions(
    topic_id: int,
    payload: GenerateQuestionsRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        questions = await generate_grounded_questions(
            db,
            topic_id=topic_id,
            question_type=payload.question_type,
            count=payload.count,
        )
        return questions
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))


@router.post("/questions/{question_id}/attempt-theory", response_model=TheoryAttemptResultOut)
async def submit_theory_attempt(
    question_id: int,
    payload: TheoryAttemptCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(select(Question).where(Question.id == question_id))
    question = res.scalar_one_or_none()
    if not question or (not question.is_published and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found")

    try:
        attempt, graded, mastery = await grade_theory_attempt(
            db, current_user.id, question, payload.answer_text
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    return TheoryAttemptResultOut(
        id=attempt.id,
        question_id=question.id,
        verdict=graded["verdict"],
        score=graded["score"],
        is_correct=attempt.is_correct,
        feedback=graded["feedback"],
        model_answer=graded["model_answer"],
        attempted_at=attempt.attempted_at,
        updated_mastery_score=mastery,
    )

