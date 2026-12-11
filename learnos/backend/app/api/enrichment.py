from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import AsyncSessionLocal, get_db
from app.core.deps import require_admin
from app.models.curriculum import IngestionJob, Lesson, Module, Subject, Topic
from app.models.user import User
from app.schemas.curriculum import LessonDetailOut, LessonResourceOut, LessonSectionOut
from app.services.enrichment.enrichment_service import (
    enrich_topic_as_draft,
    run_subject_enrichment_job,
)

router = APIRouter(prefix="/admin", tags=["Admin Enrichment"])


class IngestionJobOut(BaseModel):
    id: int
    subject_id: int
    status: str
    total_topics: int
    completed_topics: int
    error_message: str


@router.post("/topics/{topic_id}/enrich", response_model=LessonDetailOut, status_code=status.HTTP_201_CREATED)
async def enrich_topic(
    topic_id: int,
    auto_publish: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    try:
        draft = await enrich_topic_as_draft(db, topic_id, auto_publish=auto_publish)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    loaded = await db.execute(
        select(Lesson)
        .where(Lesson.id == draft.id)
        .options(selectinload(Lesson.sections), selectinload(Lesson.resources))
    )
    lesson = loaded.scalar_one()
    return LessonDetailOut(
        id=lesson.id,
        topic_id=lesson.topic_id,
        title=lesson.title,
        introduction=lesson.introduction,
        learning_objectives=lesson.learning_objectives,
        estimated_minutes=lesson.estimated_minutes,
        position=lesson.position,
        is_published=lesson.is_published,
        sections=[LessonSectionOut.model_validate(s) for s in lesson.sections],
        resources=[LessonResourceOut.model_validate(r) for r in lesson.resources],
    )


@router.post("/subjects/{subject_id}/enrich", response_model=IngestionJobOut, status_code=status.HTTP_202_ACCEPTED)
async def enrich_subject(
    subject_id: int,
    background_tasks: BackgroundTasks,
    auto_publish: bool = Query(default=True),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    subj = (await db.execute(select(Subject).where(Subject.id == subject_id))).scalar_one_or_none()
    if not subj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")

    job = IngestionJob(subject_id=subject_id, status="running", total_topics=0, completed_topics=0)
    db.add(job)
    await db.commit()
    await db.refresh(job)

    background_tasks.add_task(run_subject_enrichment_job, AsyncSessionLocal, job.id, subject_id, auto_publish)
    return IngestionJobOut(
        id=job.id,
        subject_id=job.subject_id,
        status=job.status,
        total_topics=job.total_topics,
        completed_topics=job.completed_topics,
        error_message=job.error_message,
    )


@router.get("/ingestion-jobs/{job_id}", response_model=IngestionJobOut)
async def get_ingestion_job(
    job_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return IngestionJobOut(
        id=job.id,
        subject_id=job.subject_id,
        status=job.status,
        total_topics=job.total_topics,
        completed_topics=job.completed_topics,
        error_message=job.error_message,
    )


@router.get("/drafts", response_model=list[LessonDetailOut])
async def list_pending_drafts(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(
        select(Lesson)
        .where(Lesson.review_status == "pending_review", Lesson.is_published.is_(False))
        .options(
            selectinload(Lesson.sections),
            selectinload(Lesson.resources),
            selectinload(Lesson.topic).selectinload(Topic.module).selectinload(Module.subject),
        )
        .order_by(Lesson.id.desc())
    )
    drafts = res.scalars().all()
    return [
        LessonDetailOut(
            id=d.id,
            topic_id=d.topic_id,
            title=d.title,
            introduction=d.introduction,
            learning_objectives=d.learning_objectives,
            estimated_minutes=d.estimated_minutes,
            position=d.position,
            is_published=d.is_published,
            sections=[LessonSectionOut.model_validate(s) for s in d.sections],
            resources=[LessonResourceOut.model_validate(r) for r in d.resources],
            topic_name=d.topic.name if d.topic else None,
            topic_slug=d.topic.slug if d.topic else None,
            subject_slug=d.topic.module.subject.slug if d.topic and d.topic.module and d.topic.module.subject else None,
        )
        for d in drafts
    ]


@router.post("/lessons/{lesson_id}/publish", response_model=LessonDetailOut)
async def publish_draft_lesson(
    lesson_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(
        select(Lesson)
        .where(Lesson.id == lesson_id)
        .options(selectinload(Lesson.sections), selectinload(Lesson.resources))
    )
    lesson = res.scalar_one_or_none()
    if not lesson:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")

    lesson.is_published = True
    lesson.review_status = "published"
    await db.commit()
    await db.refresh(lesson)
    return LessonDetailOut(
        id=lesson.id,
        topic_id=lesson.topic_id,
        title=lesson.title,
        introduction=lesson.introduction,
        learning_objectives=lesson.learning_objectives,
        estimated_minutes=lesson.estimated_minutes,
        position=lesson.position,
        is_published=lesson.is_published,
        sections=[LessonSectionOut.model_validate(s) for s in lesson.sections],
        resources=[LessonResourceOut.model_validate(r) for r in lesson.resources],
    )


@router.delete("/lessons/{lesson_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_draft_lesson(
    lesson_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    lesson = (await db.execute(select(Lesson).where(Lesson.id == lesson_id))).scalar_one_or_none()
    if not lesson:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")
    await db.delete(lesson)
    await db.commit()
    return None

