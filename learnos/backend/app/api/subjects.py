from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.models.curriculum import Module, Subject, Topic, TopicPrerequisite
from app.models.progress import TopicProgress, TopicStatus
from app.models.user import User, UserRole
from app.schemas.curriculum import (
    ModuleCreate,
    ModuleOut,
    ModuleUpdate,
    SubjectCreate,
    SubjectDetailOut,
    SubjectOut,
    SubjectUpdate,
    TopicBriefOut,
    TopicOut,
)

router = APIRouter(tags=["Subjects & Modules"])


@router.get("/subjects", response_model=list[SubjectOut])
async def list_subjects(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    include_unpublished: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Subject).options(selectinload(Subject.modules).selectinload(Module.topics))
    if not (include_unpublished and current_user.role == UserRole.ADMIN):
        stmt = stmt.where(Subject.is_published.is_(True))
    if category:
        stmt = stmt.where(Subject.category == category)
    if search:
        stmt = stmt.where(Subject.name.ilike(f"%{search}%"))
    stmt = stmt.order_by(Subject.category, Subject.name)

    res = await db.execute(stmt)
    subjects = res.scalars().all()

    prog_res = await db.execute(select(TopicProgress).where(TopicProgress.user_id == current_user.id))
    prog_map = {p.topic_id: p for p in prog_res.scalars().all()}

    out: list[SubjectOut] = []
    for subj in subjects:
        topics = [
            t
            for m in subj.modules
            for t in m.topics
            if t.is_published or current_user.role == UserRole.ADMIN
        ]
        total = len(topics)
        completed = sum(1 for t in topics if t.id in prog_map and prog_map[t.id].status == TopicStatus.COMPLETED)
        pct = round((completed / total) * 100.0, 1) if total > 0 else 0.0
        out.append(
            SubjectOut(
                id=subj.id,
                name=subj.name,
                slug=subj.slug,
                description=subj.description,
                category=subj.category,
                icon=subj.icon,
                difficulty=subj.difficulty,
                estimated_minutes=subj.estimated_minutes,
                is_published=subj.is_published,
                is_sample=subj.is_sample,
                created_at=subj.created_at,
                total_topics=total,
                completed_topics=completed,
                progress_percentage=pct,
            )
        )
    return out


@router.post("/subjects", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
async def create_subject(
    payload: SubjectCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    existing = await db.execute(select(Subject).where(Subject.slug == payload.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Subject slug already exists")
    subject = Subject(**payload.model_dump())
    db.add(subject)
    await db.commit()
    await db.refresh(subject)
    return SubjectOut(
        **{
            "id": subject.id,
            "name": subject.name,
            "slug": subject.slug,
            "description": subject.description,
            "category": subject.category,
            "icon": subject.icon,
            "difficulty": subject.difficulty,
            "estimated_minutes": subject.estimated_minutes,
            "is_published": subject.is_published,
            "is_sample": subject.is_sample,
            "created_at": subject.created_at,
        }
    )


@router.get("/subjects/{subject_ref}", response_model=SubjectDetailOut)
async def get_subject(
    subject_ref: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(Subject)
        .options(
            selectinload(Subject.modules)
            .selectinload(Module.topics)
            .selectinload(Topic.lessons),
            selectinload(Subject.modules)
            .selectinload(Module.topics)
            .selectinload(Topic.questions),
            selectinload(Subject.modules)
            .selectinload(Module.topics)
            .selectinload(Topic.prerequisite_links)
            .selectinload(TopicPrerequisite.prerequisite_topic),
        )
    )
    if subject_ref.isdigit():
        stmt = stmt.where(Subject.id == int(subject_ref))
    else:
        stmt = stmt.where(Subject.slug == subject_ref)

    res = await db.execute(stmt)
    subject = res.scalar_one_or_none()
    if not subject or (not subject.is_published and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")

    prog_res = await db.execute(select(TopicProgress).where(TopicProgress.user_id == current_user.id))
    prog_map = {p.topic_id: p for p in prog_res.scalars().all()}

    module_outs: list[ModuleOut] = []
    total_topics = 0
    completed_topics = 0
    for mod in subject.modules:
        topic_outs: list[TopicOut] = []
        for topic in mod.topics:
            if not topic.is_published and current_user.role != UserRole.ADMIN:
                continue
            total_topics += 1
            prog = prog_map.get(topic.id)
            t_status = prog.status.value if prog else TopicStatus.NOT_STARTED.value
            if prog and prog.status == TopicStatus.COMPLETED:
                completed_topics += 1
            topic_outs.append(
                TopicOut(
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
                        TopicBriefOut(id=link.prerequisite_topic.id, name=link.prerequisite_topic.name, slug=link.prerequisite_topic.slug)
                        for link in topic.prerequisite_links
                        if link.prerequisite_topic
                    ],
                    lesson_count=len(topic.lessons),
                    question_count=len(topic.questions),
                    status=t_status,
                    mastery_score=prog.mastery_score if prog else 0.0,
                )
            )
        module_outs.append(
            ModuleOut(
                id=mod.id,
                subject_id=mod.subject_id,
                name=mod.name,
                description=mod.description,
                position=mod.position,
                topics=topic_outs,
            )
        )

    pct = round((completed_topics / total_topics) * 100.0, 1) if total_topics > 0 else 0.0
    return SubjectDetailOut(
        id=subject.id,
        name=subject.name,
        slug=subject.slug,
        description=subject.description,
        category=subject.category,
        icon=subject.icon,
        difficulty=subject.difficulty,
        estimated_minutes=subject.estimated_minutes,
        is_published=subject.is_published,
        is_sample=subject.is_sample,
        created_at=subject.created_at,
        total_topics=total_topics,
        completed_topics=completed_topics,
        progress_percentage=pct,
        modules=module_outs,
    )


@router.put("/subjects/{subject_id}", response_model=SubjectOut)
async def update_subject(
    subject_id: int,
    payload: SubjectUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(select(Subject).where(Subject.id == subject_id))
    subject = res.scalar_one_or_none()
    if not subject:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(subject, field, value)
    await db.commit()
    await db.refresh(subject)
    return subject


@router.delete("/subjects/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subject(
    subject_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(select(Subject).where(Subject.id == subject_id))
    subject = res.scalar_one_or_none()
    if not subject:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")
    await db.delete(subject)
    await db.commit()
    return None


@router.post("/modules", response_model=ModuleOut, status_code=status.HTTP_201_CREATED)
async def create_module(
    payload: ModuleCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    subj = await db.execute(select(Subject).where(Subject.id == payload.subject_id))
    if not subj.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")
    module = Module(**payload.model_dump())
    db.add(module)
    await db.commit()
    await db.refresh(module)
    return ModuleOut(
        id=module.id,
        subject_id=module.subject_id,
        name=module.name,
        description=module.description,
        position=module.position,
        topics=[],
    )


@router.put("/modules/{module_id}", response_model=ModuleOut)
async def update_module(
    module_id: int,
    payload: ModuleUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(select(Module).where(Module.id == module_id))
    module = res.scalar_one_or_none()
    if not module:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Module not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(module, field, value)
    await db.commit()
    await db.refresh(module)
    return ModuleOut(
        id=module.id,
        subject_id=module.subject_id,
        name=module.name,
        description=module.description,
        position=module.position,
        topics=[],
    )

