from datetime import datetime, timezone
import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.models.practice import (
    Assessment,
    AssessmentAttempt,
    AssessmentQuestion,
    Question,
)
from app.models.user import User, UserRole
from app.schemas.practice import (
    AssessmentCreate,
    AssessmentDetailOut,
    AssessmentHistoryItemOut,
    AssessmentOut,
    AssessmentQuestionReviewOut,
    AssessmentResultOut,
    AssessmentStartOut,
    AssessmentSubmitRequest,
    QuestionOptionAdminOut,
    QuestionPublicOut,
)
from app.services.mastery_service import recalculate_topic_mastery

router = APIRouter(tags=["Assessments"])


@router.get("/assessments", response_model=list[AssessmentOut])
async def list_assessments(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Assessment).options(selectinload(Assessment.assessment_questions))
    if current_user.role != UserRole.ADMIN:
        stmt = stmt.where(Assessment.is_published.is_(True))
    res = await db.execute(stmt.order_by(Assessment.id))
    assessments = res.scalars().all()
    return [
        AssessmentOut(
            id=a.id,
            subject_id=a.subject_id,
            topic_id=a.topic_id,
            title=a.title,
            description=a.description,
            duration_minutes=a.duration_minutes,
            total_marks=a.total_marks,
            is_published=a.is_published,
            question_count=len(a.assessment_questions),
        )
        for a in assessments
    ]


@router.post("/assessments", response_model=AssessmentOut, status_code=status.HTTP_201_CREATED)
async def create_assessment(
    payload: AssessmentCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    q_res = await db.execute(select(Question).where(Question.id.in_(payload.question_ids)))
    questions = {q.id: q for q in q_res.scalars().all()}
    if len(questions) != len(set(payload.question_ids)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="One or more question IDs do not exist")

    total_marks = sum(questions[qid].marks for qid in payload.question_ids)
    assessment = Assessment(
        subject_id=payload.subject_id,
        topic_id=payload.topic_id,
        title=payload.title,
        description=payload.description,
        duration_minutes=payload.duration_minutes,
        total_marks=total_marks,
        is_published=payload.is_published,
    )
    db.add(assessment)
    await db.flush()

    for idx, qid in enumerate(payload.question_ids):
        db.add(
            AssessmentQuestion(
                assessment_id=assessment.id,
                question_id=qid,
                position=idx,
                marks=questions[qid].marks,
            )
        )
    await db.commit()
    await db.refresh(assessment)
    return AssessmentOut(
        id=assessment.id,
        subject_id=assessment.subject_id,
        topic_id=assessment.topic_id,
        title=assessment.title,
        description=assessment.description,
        duration_minutes=assessment.duration_minutes,
        total_marks=assessment.total_marks,
        is_published=assessment.is_published,
        question_count=len(payload.question_ids),
    )


@router.get("/assessments/history", response_model=list[AssessmentHistoryItemOut])
async def get_assessment_history(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(AssessmentAttempt)
        .where(AssessmentAttempt.user_id == current_user.id, AssessmentAttempt.submitted_at.is_not(None))
        .options(selectinload(AssessmentAttempt.assessment))
        .order_by(AssessmentAttempt.submitted_at.desc())
    )
    attempts = res.scalars().all()
    return [
        AssessmentHistoryItemOut(
            attempt_id=a.id,
            assessment_id=a.assessment_id,
            assessment_title=a.assessment.title if a.assessment else "",
            score=a.score,
            max_score=a.max_score,
            percentage=round((a.score / a.max_score) * 100.0, 1) if a.max_score > 0 else 0.0,
            submitted_at=a.submitted_at,
        )
        for a in attempts
    ]


@router.get("/assessments/{assessment_id}", response_model=AssessmentDetailOut)
async def get_assessment(
    assessment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(Assessment)
        .where(Assessment.id == assessment_id)
        .options(
            selectinload(Assessment.assessment_questions)
            .selectinload(AssessmentQuestion.question)
            .selectinload(Question.options)
        )
    )
    assessment = res.scalar_one_or_none()
    if not assessment or (not assessment.is_published and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")

    questions = [
        QuestionPublicOut.model_validate(aq.question)
        for aq in assessment.assessment_questions
        if aq.question
    ]
    return AssessmentDetailOut(
        id=assessment.id,
        subject_id=assessment.subject_id,
        topic_id=assessment.topic_id,
        title=assessment.title,
        description=assessment.description,
        duration_minutes=assessment.duration_minutes,
        total_marks=assessment.total_marks,
        is_published=assessment.is_published,
        question_count=len(questions),
        questions=questions,
    )


@router.post("/assessments/{assessment_id}/start", response_model=AssessmentStartOut)
async def start_assessment(
    assessment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(select(Assessment).where(Assessment.id == assessment_id))
    assessment = res.scalar_one_or_none()
    if not assessment or (not assessment.is_published and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")

    attempt = AssessmentAttempt(
        user_id=current_user.id,
        assessment_id=assessment.id,
        score=0.0,
        max_score=float(assessment.total_marks),
    )
    db.add(attempt)
    await db.commit()
    await db.refresh(attempt)
    return AssessmentStartOut(
        attempt_id=attempt.id,
        assessment_id=assessment.id,
        started_at=attempt.started_at,
        duration_minutes=assessment.duration_minutes,
    )


@router.post("/assessments/{assessment_id}/submit", response_model=AssessmentResultOut)
async def submit_assessment(
    assessment_id: int,
    payload: AssessmentSubmitRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(Assessment)
        .where(Assessment.id == assessment_id)
        .options(
            selectinload(Assessment.assessment_questions)
            .selectinload(AssessmentQuestion.question)
            .selectinload(Question.options)
        )
    )
    assessment = res.scalar_one_or_none()
    if not assessment or (not assessment.is_published and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")

    attempt: AssessmentAttempt | None = None
    if payload.attempt_id:
        att_res = await db.execute(
            select(AssessmentAttempt).where(
                AssessmentAttempt.id == payload.attempt_id,
                AssessmentAttempt.user_id == current_user.id,
                AssessmentAttempt.assessment_id == assessment.id,
            )
        )
        attempt = att_res.scalar_one_or_none()

    if not attempt:
        attempt = AssessmentAttempt(
            user_id=current_user.id,
            assessment_id=assessment.id,
            max_score=float(assessment.total_marks),
        )
        db.add(attempt)

    total_score = 0.0
    max_score = 0.0
    review: list[AssessmentQuestionReviewOut] = []
    touched_topics: set[int] = set()

    for aq in assessment.assessment_questions:
        q = aq.question
        if not q:
            continue
        touched_topics.add(q.topic_id)
        max_score += aq.marks
        selected_opt_id = payload.answers.get(q.id)
        correct_opt = next((o for o in q.options if o.is_correct), None)
        is_correct = bool(correct_opt and selected_opt_id == correct_opt.id)
        marks_awarded = float(aq.marks) if is_correct else 0.0
        total_score += marks_awarded

        review.append(
            AssessmentQuestionReviewOut(
                question_id=q.id,
                question_text=q.question_text,
                selected_option_id=selected_opt_id,
                correct_option_id=correct_opt.id if correct_opt else None,
                is_correct=is_correct,
                marks_awarded=marks_awarded,
                max_marks=aq.marks,
                explanation=q.explanation,
                options=[QuestionOptionAdminOut.model_validate(o) for o in q.options],
            )
        )

    now = datetime.now(timezone.utc)
    attempt.score = total_score
    attempt.max_score = max_score
    attempt.answers_json = json.dumps({str(k): v for k, v in payload.answers.items()})
    attempt.submitted_at = now
    await db.flush()

    for tid in touched_topics:
        await recalculate_topic_mastery(db, current_user.id, tid)

    await db.commit()
    await db.refresh(attempt)

    pct = round((total_score / max_score) * 100.0, 1) if max_score > 0 else 0.0
    return AssessmentResultOut(
        attempt_id=attempt.id,
        assessment_id=assessment.id,
        assessment_title=assessment.title,
        score=total_score,
        max_score=max_score,
        percentage=pct,
        started_at=attempt.started_at,
        submitted_at=now,
        review=review,
    )

