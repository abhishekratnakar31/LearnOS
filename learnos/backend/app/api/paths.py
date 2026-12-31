from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal, get_db
from app.core.deps import get_current_user
from app.models.curriculum import IngestionJob, Subject, UserLearningPath
from app.models.user import User
from app.services.enrichment.path_builder_service import (
    create_path_shell_and_job,
    create_subject_rewrite_job,
    generate_curriculum_preview,
    organize_subject_semantically,
    run_progressive_path_build,
    run_subject_rewrite_job,
    suggest_subtopics,
    synthesize_topic_from_notes_and_sources,
)

router = APIRouter(prefix="/paths", tags=["Automated Learning Paths"])


class SuggestSubtopicsRequest(BaseModel):
    domain: str = Field(min_length=2, max_length=120)
    learning_mode: str = "scratch"


class PreviewRequest(BaseModel):
    domain: str = Field(min_length=2, max_length=120)
    selected_subtopics: list[str] = Field(min_length=1)
    learning_mode: str = "scratch"


class PreviewTopicItem(BaseModel):
    name: str
    description: str = ""
    difficulty: str = "beginner"
    estimated_minutes: int = 25
    prerequisite_names: list[str] = Field(default_factory=list)
    in_library: bool = False
    existing_topic_id: int | None = None
    include: bool = True


class PreviewModuleItem(BaseModel):
    name: str
    description: str = ""
    topics: list[PreviewTopicItem]


class BuildPathRequest(BaseModel):
    domain: str
    learning_mode: str = "scratch"
    subject_name: str
    subject_description: str = ""
    modules: list[PreviewModuleItem]


@router.post("/suggest-subtopics")
async def api_suggest_subtopics(
    payload: SuggestSubtopicsRequest,
    _: User = Depends(get_current_user),
):
    try:
        subtopics = await suggest_subtopics(payload.domain, payload.learning_mode)
        return {"domain": payload.domain, "subtopics": subtopics}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))


@router.post("/preview")
async def api_preview_path(
    payload: PreviewRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        return await generate_curriculum_preview(
            db, payload.domain, payload.selected_subtopics, payload.learning_mode
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))


@router.post("/build", status_code=status.HTTP_202_ACCEPTED)
async def api_build_path(
    payload: BuildPathRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subject, job, topic_ids = await create_path_shell_and_job(db, current_user.id, payload.model_dump())
    if topic_ids:
        background_tasks.add_task(
            run_progressive_path_build, AsyncSessionLocal, job.id, payload.domain, topic_ids
        )
    return {
        "job_id": job.id,
        "subject_id": subject.id,
        "subject_slug": subject.slug,
        "subject_name": subject.name,
        "total_topics": job.total_topics,
        "status": job.status,
    }


@router.get("/jobs/{job_id}")
async def api_get_path_job(
    job_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    subj = (await db.execute(select(Subject).where(Subject.id == job.subject_id))).scalar_one_or_none()
    return {
        "id": job.id,
        "subject_id": job.subject_id,
        "subject_slug": subj.slug if subj else None,
        "status": job.status,
        "total_topics": job.total_topics,
        "completed_topics": job.completed_topics,
        "error_message": job.error_message,
    }


@router.get("/subjects/{subject_id}/job")
async def api_get_subject_latest_job(
    subject_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    res = await db.execute(
        select(IngestionJob)
        .where(IngestionJob.subject_id == subject_id)
        .order_by(IngestionJob.id.desc())
        .limit(1)
    )
    job = res.scalar_one_or_none()
    if not job:
        return {
            "status": "completed",
            "total_topics": 0,
            "completed_topics": 0,
            "estimated_seconds_remaining": 0,
            "error_message": "",
        }
    remaining = max(0, job.total_topics - job.completed_topics)
    return {
        "id": job.id,
        "status": job.status,
        "total_topics": job.total_topics,
        "completed_topics": job.completed_topics,
        "estimated_seconds_remaining": remaining * 12 if job.status == "running" else 0,
        "error_message": job.error_message,
    }


@router.get("/active-jobs")
async def api_get_active_jobs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return any running build jobs for the current user's learning paths."""
    res = await db.execute(
        select(IngestionJob, Subject)
        .join(UserLearningPath, UserLearningPath.subject_id == IngestionJob.subject_id)
        .join(Subject, Subject.id == IngestionJob.subject_id)
        .where(
            UserLearningPath.user_id == current_user.id,
            IngestionJob.status == "running",
        )
        .order_by(IngestionJob.id.desc())
    )
    rows = res.all()
    return [
        {
            "job_id": job.id,
            "subject_id": subj.id,
            "subject_slug": subj.slug,
            "subject_name": subj.name,
            "completed_topics": job.completed_topics,
            "total_topics": job.total_topics,
            "status": job.status,
            "error_message": job.error_message,
        }
        for job, subj in rows
    ]


@router.get("/my")
async def api_my_learning_paths(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(UserLearningPath, Subject)
        .join(Subject, Subject.id == UserLearningPath.subject_id)
        .where(UserLearningPath.user_id == current_user.id)
        .order_by(UserLearningPath.created_at.desc())
    )
    rows = res.all()
    if not rows:
        return []

    subject_ids = [subj.id for _, subj in rows]
    jobs_res = await db.execute(
        select(IngestionJob)
        .where(IngestionJob.subject_id.in_(subject_ids))
        .order_by(IngestionJob.id.desc())
    )
    latest_job_by_subject: dict[int, IngestionJob] = {}
    for j in jobs_res.scalars().all():
        if j.subject_id not in latest_job_by_subject:
            latest_job_by_subject[j.subject_id] = j

    return [
        {
            "id": p.id,
            "title": p.title,
            "domain": p.domain,
            "learning_mode": p.learning_mode,
            "subject_id": p.subject_id,
            "subject_slug": subj.slug,
            "job_status": latest_job_by_subject[p.subject_id].status if p.subject_id in latest_job_by_subject else "completed",
            "completed_topics": latest_job_by_subject[p.subject_id].completed_topics if p.subject_id in latest_job_by_subject else 0,
            "total_topics": latest_job_by_subject[p.subject_id].total_topics if p.subject_id in latest_job_by_subject else 0,
            "created_at": p.created_at,
        }
        for p, subj in rows
    ]


@router.delete("/subjects/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
async def api_delete_my_learning_path(
    subject_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    paths_res = await db.execute(
        select(UserLearningPath).where(UserLearningPath.subject_id == subject_id)
    )
    for up in paths_res.scalars().all():
        await db.delete(up)

    subj = (await db.execute(select(Subject).where(Subject.id == subject_id))).scalar_one_or_none()
    if not subj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")
    await db.delete(subj)
    await db.commit()
    return None


@router.post("/subjects/{subject_id}/organize")
async def api_organize_subject(
    subject_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        await organize_subject_semantically(db, subject_id)
        return {"status": "ok"}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))


@router.post("/topics/{topic_id}/synthesize")
async def api_synthesize_topic(
    topic_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        topic = await synthesize_topic_from_notes_and_sources(db, topic_id)
        return {"status": "ok", "topic_id": topic.id, "topic_name": topic.name}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))


@router.post("/subjects/{subject_id}/synthesize", status_code=status.HTTP_202_ACCEPTED)
async def api_synthesize_subject(
    subject_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        job, topic_ids = await create_subject_rewrite_job(db, subject_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if topic_ids:
        background_tasks.add_task(run_subject_rewrite_job, AsyncSessionLocal, job.id, subject_id, topic_ids)
    return {
        "job_id": job.id,
        "subject_id": subject_id,
        "total_topics": job.total_topics,
        "status": job.status,
    }

