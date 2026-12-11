from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.models.curriculum import Module, Topic, TopicPrerequisite
from app.models.progress import TopicProgress, TopicStatus
from app.models.user import User, UserRole
from app.schemas.curriculum import TopicBriefOut, TopicCreate, TopicOut, TopicPrerequisiteUpdate, TopicUpdate
from app.services.curriculum_service import validate_no_prerequisite_cycle

router = APIRouter(tags=["Topics"])


def _serialize_topic(topic: Topic, prog: TopicProgress | None) -> TopicOut:
    return TopicOut(
        id=topic.id,
        module_id=topic.module_id,
        name=topic.name,
        slug=topic.slug,
        description=topic.description,
        difficulty=topic.difficulty,
        estimated_minutes=topic.estimated_minutes,
        position=topic.position,
        is_published=topic.is_published,
        prerequisites=[
            TopicBriefOut(
                id=link.prerequisite_topic.id,
                name=link.prerequisite_topic.name,
                slug=link.prerequisite_topic.slug,
            )
            for link in topic.prerequisite_links
            if link.prerequisite_topic
        ],
        lesson_count=len(topic.lessons),
        question_count=len(topic.questions),
        status=prog.status.value if prog else TopicStatus.NOT_STARTED.value,
        mastery_score=prog.mastery_score if prog else 0.0,
    )


@router.get("/topics", response_model=list[TopicOut])
async def list_topics(
    search: str | None = Query(default=None),
    include_unpublished: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Topic).options(
        selectinload(Topic.lessons),
        selectinload(Topic.questions),
        selectinload(Topic.prerequisite_links).selectinload(TopicPrerequisite.prerequisite_topic),
    )
    if not (include_unpublished and current_user.role == UserRole.ADMIN):
        stmt = stmt.where(Topic.is_published.is_(True))
    if search:
        stmt = stmt.where(Topic.name.ilike(f"%{search}%"))
    stmt = stmt.order_by(Topic.module_id, Topic.position)

    res = await db.execute(stmt)
    topics = res.scalars().all()
    prog_res = await db.execute(select(TopicProgress).where(TopicProgress.user_id == current_user.id))
    prog_map = {p.topic_id: p for p in prog_res.scalars().all()}
    return [_serialize_topic(t, prog_map.get(t.id)) for t in topics]


@router.get("/subjects/{subject_id}/topics", response_model=list[TopicOut])
async def list_subject_topics(
    subject_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(Topic)
        .join(Module, Topic.module_id == Module.id)
        .where(Module.subject_id == subject_id)
        .options(
            selectinload(Topic.lessons),
            selectinload(Topic.questions),
            selectinload(Topic.prerequisite_links).selectinload(TopicPrerequisite.prerequisite_topic),
        )
        .order_by(Module.position, Topic.position)
    )
    if current_user.role != UserRole.ADMIN:
        stmt = stmt.where(Topic.is_published.is_(True))
    res = await db.execute(stmt)
    topics = res.scalars().all()
    prog_res = await db.execute(select(TopicProgress).where(TopicProgress.user_id == current_user.id))
    prog_map = {p.topic_id: p for p in prog_res.scalars().all()}
    return [_serialize_topic(t, prog_map.get(t.id)) for t in topics]


@router.get("/topics/{topic_ref}", response_model=TopicOut)
async def get_topic(
    topic_ref: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Topic).options(
        selectinload(Topic.lessons),
        selectinload(Topic.questions),
        selectinload(Topic.prerequisite_links).selectinload(TopicPrerequisite.prerequisite_topic),
    )
    if topic_ref.isdigit():
        stmt = stmt.where(Topic.id == int(topic_ref))
    else:
        stmt = stmt.where(Topic.slug == topic_ref)
    res = await db.execute(stmt)
    topic = res.scalar_one_or_none()
    if not topic or (not topic.is_published and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    prog_res = await db.execute(
        select(TopicProgress).where(TopicProgress.user_id == current_user.id, TopicProgress.topic_id == topic.id)
    )
    prog = prog_res.scalar_one_or_none()
    return _serialize_topic(topic, prog)


@router.post("/topics", response_model=TopicOut, status_code=status.HTTP_201_CREATED)
async def create_topic(
    payload: TopicCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    mod = await db.execute(select(Module).where(Module.id == payload.module_id))
    if not mod.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Module not found")

    data = payload.model_dump(exclude={"prerequisite_ids"})
    topic = Topic(**data)
    db.add(topic)
    await db.flush()

    if payload.prerequisite_ids:
        await validate_no_prerequisite_cycle(db, topic.id, payload.prerequisite_ids)
        for pid in payload.prerequisite_ids:
            db.add(TopicPrerequisite(topic_id=topic.id, prerequisite_topic_id=pid))

    await db.commit()
    res = await db.execute(
        select(Topic)
        .where(Topic.id == topic.id)
        .options(
            selectinload(Topic.lessons),
            selectinload(Topic.questions),
            selectinload(Topic.prerequisite_links).selectinload(TopicPrerequisite.prerequisite_topic),
        )
    )
    return _serialize_topic(res.scalar_one(), None)


@router.put("/topics/{topic_id}", response_model=TopicOut)
async def update_topic(
    topic_id: int,
    payload: TopicUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(select(Topic).where(Topic.id == topic_id))
    topic = res.scalar_one_or_none()
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    updates = payload.model_dump(exclude_unset=True, exclude={"prerequisite_ids"})
    for field, value in updates.items():
        setattr(topic, field, value)

    if payload.prerequisite_ids is not None:
        await validate_no_prerequisite_cycle(db, topic.id, payload.prerequisite_ids)
        await db.execute(delete(TopicPrerequisite).where(TopicPrerequisite.topic_id == topic.id))
        for pid in payload.prerequisite_ids:
            db.add(TopicPrerequisite(topic_id=topic.id, prerequisite_topic_id=pid))

    await db.commit()
    refreshed = await db.execute(
        select(Topic)
        .where(Topic.id == topic.id)
        .options(
            selectinload(Topic.lessons),
            selectinload(Topic.questions),
            selectinload(Topic.prerequisite_links).selectinload(TopicPrerequisite.prerequisite_topic),
        )
    )
    return _serialize_topic(refreshed.scalar_one(), None)


@router.post("/topics/{topic_id}/prerequisites", response_model=TopicOut)
async def set_topic_prerequisites(
    topic_id: int,
    payload: TopicPrerequisiteUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(select(Topic).where(Topic.id == topic_id))
    topic = res.scalar_one_or_none()
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    await validate_no_prerequisite_cycle(db, topic_id, payload.prerequisite_ids)
    await db.execute(delete(TopicPrerequisite).where(TopicPrerequisite.topic_id == topic_id))
    for pid in payload.prerequisite_ids:
        db.add(TopicPrerequisite(topic_id=topic_id, prerequisite_topic_id=pid))
    await db.commit()

    refreshed = await db.execute(
        select(Topic)
        .where(Topic.id == topic_id)
        .options(
            selectinload(Topic.lessons),
            selectinload(Topic.questions),
            selectinload(Topic.prerequisite_links).selectinload(TopicPrerequisite.prerequisite_topic),
        )
    )
    return _serialize_topic(refreshed.scalar_one(), None)

