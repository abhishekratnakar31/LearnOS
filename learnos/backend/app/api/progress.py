from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.curriculum import Module, Subject, Topic
from app.models.practice import PracticeAttempt
from app.models.progress import TopicProgress, TopicStatus
from app.models.user import User
from app.schemas.progress import (
    ProgressOverviewOut,
    SubjectProgressOut,
    TodayRecommendationItem,
    TopicProgressOut,
)

router = APIRouter(tags=["Progress & Dashboard"])


async def _compute_streak_days(db: AsyncSession, user_id: int) -> int:
    """Count consecutive days (ending today or yesterday) with study or practice activity."""
    prog_res = await db.execute(
        select(TopicProgress.last_studied_at).where(
            TopicProgress.user_id == user_id, TopicProgress.last_studied_at.is_not(None)
        )
    )
    prac_res = await db.execute(
        select(PracticeAttempt.attempted_at).where(PracticeAttempt.user_id == user_id)
    )
    dates = {dt.date() for (dt,) in prog_res.all() if dt} | {dt.date() for (dt,) in prac_res.all() if dt}
    if not dates:
        return 0

    today = datetime.now(timezone.utc).date()
    cursor = today if today in dates else (today - timedelta(days=1))
    if cursor not in dates:
        return 0

    streak = 0
    while cursor in dates:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


@router.get("/progress/overview", response_model=ProgressOverviewOut)
async def get_progress_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subj_res = await db.execute(select(func.count(Subject.id)).where(Subject.is_published.is_(True)))
    total_subjects = subj_res.scalar_one() or 0

    topics_res = await db.execute(
        select(Topic)
        .join(Module, Topic.module_id == Module.id)
        .join(Subject, Module.subject_id == Subject.id)
        .where(Topic.is_published.is_(True), Subject.is_published.is_(True))
        .options(selectinload(Topic.module).selectinload(Module.subject), selectinload(Topic.lessons))
        .order_by(Module.subject_id, Module.position, Topic.position)
    )
    all_topics = topics_res.scalars().all()
    total_topics = len(all_topics)

    prog_res = await db.execute(
        select(TopicProgress)
        .where(TopicProgress.user_id == current_user.id)
        .options(selectinload(TopicProgress.topic).selectinload(Topic.module).selectinload(Module.subject))
        .order_by(TopicProgress.last_studied_at.desc())
    )
    progress_rows = prog_res.scalars().all()
    prog_map = {p.topic_id: p for p in progress_rows}

    subjects_started = len({p.topic.module.subject_id for p in progress_rows if p.topic and p.topic.module})
    completed = sum(1 for p in progress_rows if p.status == TopicStatus.COMPLETED)
    in_progress = sum(1 for p in progress_rows if p.status == TopicStatus.IN_PROGRESS)
    needs_revision = sum(1 for p in progress_rows if p.status == TopicStatus.NEEDS_REVISION)

    prac_res = await db.execute(
        select(
            func.count(PracticeAttempt.id),
            func.sum(case((PracticeAttempt.is_correct.is_(True), 1), else_=0)),
        ).where(PracticeAttempt.user_id == current_user.id)
    )
    q_attempted, q_correct = prac_res.one()
    q_attempted = q_attempted or 0
    q_correct = int(q_correct or 0)
    accuracy = round((q_correct / q_attempted) * 100.0, 1) if q_attempted > 0 else 0.0

    recent_activity = [
        TopicProgressOut(
            topic_id=p.topic_id,
            topic_name=p.topic.name if p.topic else None,
            topic_slug=p.topic.slug if p.topic else None,
            status=p.status,
            completion_percentage=p.completion_percentage,
            mastery_score=p.mastery_score,
            last_studied_at=p.last_studied_at,
        )
        for p in progress_rows[:5]
    ]

    weak_areas = [
        TopicProgressOut(
            topic_id=p.topic_id,
            topic_name=p.topic.name if p.topic else None,
            topic_slug=p.topic.slug if p.topic else None,
            status=p.status,
            completion_percentage=p.completion_percentage,
            mastery_score=p.mastery_score,
            last_studied_at=p.last_studied_at,
        )
        for p in progress_rows
        if p.status == TopicStatus.NEEDS_REVISION or (p.mastery_score > 0 and p.mastery_score < 60.0)
    ][:5]

    # Rule-based "Today's Learning" recommendations
    todays_learning: list[TodayRecommendationItem] = []
    for p in progress_rows:
        if p.status == TopicStatus.NEEDS_REVISION and p.topic and p.topic.module and p.topic.module.subject:
            todays_learning.append(
                TodayRecommendationItem(
                    kind="revise",
                    title=f"Revise {p.topic.name}",
                    subtitle=f"Mastery {p.mastery_score:.0f}% — review key concepts & retry practice",
                    href=f"/subjects/{p.topic.module.subject.slug}/topics/{p.topic.slug}",
                )
            )
            if len(todays_learning) >= 2:
                break

    for t in all_topics:
        if t.id not in prog_map or prog_map[t.id].status == TopicStatus.NOT_STARTED:
            todays_learning.append(
                TodayRecommendationItem(
                    kind="learn",
                    title=f"Study {t.name}",
                    subtitle=f"{t.module.subject.name} · {t.estimated_minutes} min",
                    href=f"/subjects/{t.module.subject.slug}/topics/{t.slug}",
                )
            )
            break

    if all_topics:
        first_topic = all_topics[0]
        todays_learning.append(
            TodayRecommendationItem(
                kind="practice",
                title=f"Practice questions on {first_topic.name}",
                subtitle="Test your understanding with topic MCQs",
                href=f"/practice/{first_topic.id}",
            )
        )

    recommended_next = todays_learning[0] if todays_learning else None
    streak = await _compute_streak_days(db, current_user.id)

    return ProgressOverviewOut(
        total_subjects=total_subjects,
        subjects_started=subjects_started,
        total_topics=total_topics,
        topics_completed=completed,
        topics_in_progress=in_progress,
        topics_needs_revision=needs_revision,
        learning_streak_days=streak,
        questions_attempted=q_attempted,
        questions_correct=q_correct,
        practice_accuracy=accuracy,
        recent_activity=recent_activity,
        weak_areas=weak_areas,
        recommended_next=recommended_next,
        todays_learning=todays_learning,
    )


@router.get("/progress/subjects", response_model=list[SubjectProgressOut])
async def get_subjects_progress(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subj_res = await db.execute(
        select(Subject)
        .where(Subject.is_published.is_(True))
        .options(selectinload(Subject.modules).selectinload(Module.topics))
        .order_by(Subject.name)
    )
    subjects = subj_res.scalars().all()

    prog_res = await db.execute(select(TopicProgress).where(TopicProgress.user_id == current_user.id))
    prog_map = {p.topic_id: p for p in prog_res.scalars().all()}

    out: list[SubjectProgressOut] = []
    for subj in subjects:
        topics = [t for m in subj.modules for t in m.topics if t.is_published]
        total = len(topics)
        completed = sum(1 for t in topics if t.id in prog_map and prog_map[t.id].status == TopicStatus.COMPLETED)
        in_prog = sum(1 for t in topics if t.id in prog_map and prog_map[t.id].status == TopicStatus.IN_PROGRESS)
        needs_rev = sum(1 for t in topics if t.id in prog_map and prog_map[t.id].status == TopicStatus.NEEDS_REVISION)
        mastery_vals = [prog_map[t.id].mastery_score for t in topics if t.id in prog_map]
        avg_mastery = round(sum(mastery_vals) / len(mastery_vals), 1) if mastery_vals else 0.0
        pct = round((completed / total) * 100.0, 1) if total > 0 else 0.0
        out.append(
            SubjectProgressOut(
                subject_id=subj.id,
                subject_name=subj.name,
                subject_slug=subj.slug,
                category=subj.category,
                total_topics=total,
                completed_topics=completed,
                in_progress_topics=in_prog,
                needs_revision_topics=needs_rev,
                average_mastery=avg_mastery,
                progress_percentage=pct,
            )
        )
    return out


@router.get("/progress/topics/{topic_id}", response_model=TopicProgressOut)
async def get_topic_progress(
    topic_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(TopicProgress)
        .where(TopicProgress.user_id == current_user.id, TopicProgress.topic_id == topic_id)
        .options(selectinload(TopicProgress.topic))
    )
    prog = res.scalar_one_or_none()
    if not prog:
        return TopicProgressOut(
            topic_id=topic_id,
            status=TopicStatus.NOT_STARTED,
            completion_percentage=0.0,
            mastery_score=0.0,
            last_studied_at=None,
        )
    return TopicProgressOut(
        topic_id=prog.topic_id,
        topic_name=prog.topic.name if prog.topic else None,
        topic_slug=prog.topic.slug if prog.topic else None,
        status=prog.status,
        completion_percentage=prog.completion_percentage,
        mastery_score=prog.mastery_score,
        last_studied_at=prog.last_studied_at,
    )


@router.post("/progress/topics/{topic_id}/complete", response_model=TopicProgressOut)
async def mark_topic_complete(
    topic_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    topic_res = await db.execute(select(Topic).where(Topic.id == topic_id))
    topic = topic_res.scalar_one_or_none()
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    res = await db.execute(
        select(TopicProgress).where(TopicProgress.user_id == current_user.id, TopicProgress.topic_id == topic_id)
    )
    prog = res.scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if not prog:
        prog = TopicProgress(
            user_id=current_user.id,
            topic_id=topic_id,
            status=TopicStatus.COMPLETED,
            completion_percentage=100.0,
            mastery_score=0.0,
            last_studied_at=now,
        )
        db.add(prog)
    else:
        prog.completion_percentage = 100.0
        if prog.status != TopicStatus.NEEDS_REVISION:
            prog.status = TopicStatus.COMPLETED
        prog.last_studied_at = now

    await db.commit()
    await db.refresh(prog)
    return TopicProgressOut(
        topic_id=prog.topic_id,
        topic_name=topic.name,
        topic_slug=topic.slug,
        status=prog.status,
        completion_percentage=prog.completion_percentage,
        mastery_score=prog.mastery_score,
        last_studied_at=prog.last_studied_at,
    )

