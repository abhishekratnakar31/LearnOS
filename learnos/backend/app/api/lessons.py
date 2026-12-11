from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.models.curriculum import Lesson, LessonResource, LessonSection, Module, Subject, Topic
from app.models.progress import TopicProgress, TopicStatus
from app.models.user import User, UserRole
from app.schemas.curriculum import (
    LessonCreate,
    LessonDetailOut,
    LessonResourceCreate,
    LessonResourceOut,
    LessonSectionCreate,
    LessonSectionOut,
    LessonSectionUpdate,
    LessonSummaryOut,
    LessonUpdate,
    SectionReorderRequest,
)

router = APIRouter(tags=["Lessons"])


@router.get("/topics/{topic_id}/lessons", response_model=list[LessonSummaryOut])
async def list_topic_lessons(
    topic_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Lesson).where(Lesson.topic_id == topic_id).order_by(Lesson.position)
    if current_user.role != UserRole.ADMIN:
        stmt = stmt.where(Lesson.is_published.is_(True))
    res = await db.execute(stmt)
    return res.scalars().all()


@router.get("/lessons/{lesson_id}", response_model=LessonDetailOut)
async def get_lesson(
    lesson_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(Lesson)
        .where(Lesson.id == lesson_id)
        .options(
            selectinload(Lesson.sections),
            selectinload(Lesson.resources),
            selectinload(Lesson.topic).selectinload(Topic.module).selectinload(Module.subject),
        )
    )
    res = await db.execute(stmt)
    lesson = res.scalar_one_or_none()
    if not lesson or (not lesson.is_published and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")

    # Auto-record topic as In Progress & update last_studied_at when a student opens a lesson
    if current_user.role == UserRole.STUDENT:
        prog_res = await db.execute(
            select(TopicProgress).where(
                TopicProgress.user_id == current_user.id, TopicProgress.topic_id == lesson.topic_id
            )
        )
        prog = prog_res.scalar_one_or_none()
        if not prog:
            prog = TopicProgress(
                user_id=current_user.id,
                topic_id=lesson.topic_id,
                status=TopicStatus.IN_PROGRESS,
                completion_percentage=10.0,
                mastery_score=0.0,
                last_studied_at=datetime.now(timezone.utc),
            )
            db.add(prog)
        else:
            prog.last_studied_at = datetime.now(timezone.utc)
            if prog.status == TopicStatus.NOT_STARTED:
                prog.status = TopicStatus.IN_PROGRESS
        await db.commit()

    # Prev/Next topic navigation within the same subject
    subject = lesson.topic.module.subject
    siblings_res = await db.execute(
        select(Topic)
        .join(Module, Topic.module_id == Module.id)
        .where(Module.subject_id == subject.id, Topic.is_published.is_(True))
        .order_by(Module.position, Topic.position)
    )
    siblings = siblings_res.scalars().all()
    prev_slug = None
    next_slug = None
    for idx, t in enumerate(siblings):
        if t.id == lesson.topic_id:
            if idx > 0:
                prev_slug = siblings[idx - 1].slug
            if idx + 1 < len(siblings):
                next_slug = siblings[idx + 1].slug
            break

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
        previous_topic_slug=prev_slug,
        next_topic_slug=next_slug,
        subject_slug=subject.slug,
        topic_slug=lesson.topic.slug,
        topic_name=lesson.topic.name,
    )


@router.post("/lessons", response_model=LessonDetailOut, status_code=status.HTTP_201_CREATED)
async def create_lesson(
    payload: LessonCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    topic_res = await db.execute(select(Topic).where(Topic.id == payload.topic_id))
    if not topic_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    lesson = Lesson(
        topic_id=payload.topic_id,
        title=payload.title,
        introduction=payload.introduction,
        learning_objectives=payload.learning_objectives,
        estimated_minutes=payload.estimated_minutes,
        position=payload.position,
        is_published=payload.is_published,
    )
    db.add(lesson)
    await db.flush()

    for idx, sec in enumerate(payload.sections):
        db.add(
            LessonSection(
                lesson_id=lesson.id,
                title=sec.title,
                section_type=sec.section_type,
                content=sec.content,
                language=sec.language,
                position=sec.position if sec.position else idx,
            )
        )
    for res_item in payload.resources:
        db.add(LessonResource(lesson_id=lesson.id, **res_item.model_dump()))

    await db.commit()
    loaded = await db.execute(
        select(Lesson)
        .where(Lesson.id == lesson.id)
        .options(selectinload(Lesson.sections), selectinload(Lesson.resources))
    )
    created = loaded.scalar_one()
    return LessonDetailOut(
        id=created.id,
        topic_id=created.topic_id,
        title=created.title,
        introduction=created.introduction,
        learning_objectives=created.learning_objectives,
        estimated_minutes=created.estimated_minutes,
        position=created.position,
        is_published=created.is_published,
        sections=[LessonSectionOut.model_validate(s) for s in created.sections],
        resources=[LessonResourceOut.model_validate(r) for r in created.resources],
    )


@router.put("/lessons/{lesson_id}", response_model=LessonSummaryOut)
async def update_lesson(
    lesson_id: int,
    payload: LessonUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(select(Lesson).where(Lesson.id == lesson_id))
    lesson = res.scalar_one_or_none()
    if not lesson:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(lesson, field, value)
    await db.commit()
    await db.refresh(lesson)
    return lesson


@router.post("/lessons/{lesson_id}/sections", response_model=LessonSectionOut, status_code=status.HTTP_201_CREATED)
async def add_lesson_section(
    lesson_id: int,
    payload: LessonSectionCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(select(Lesson).where(Lesson.id == lesson_id))
    if not res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")
    section = LessonSection(lesson_id=lesson_id, **payload.model_dump())
    db.add(section)
    await db.commit()
    await db.refresh(section)
    return section


@router.put("/lessons/sections/{section_id}", response_model=LessonSectionOut)
async def update_lesson_section(
    section_id: int,
    payload: LessonSectionUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(select(LessonSection).where(LessonSection.id == section_id))
    section = res.scalar_one_or_none()
    if not section:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(section, field, value)
    await db.commit()
    await db.refresh(section)
    return section


@router.delete("/lessons/sections/{section_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lesson_section(
    section_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(select(LessonSection).where(LessonSection.id == section_id))
    section = res.scalar_one_or_none()
    if not section:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section not found")
    await db.delete(section)
    await db.commit()
    return None


@router.put("/lessons/{lesson_id}/sections/reorder", response_model=list[LessonSectionOut])
async def reorder_lesson_sections(
    lesson_id: int,
    payload: SectionReorderRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(select(LessonSection).where(LessonSection.lesson_id == lesson_id))
    sections = {s.id: s for s in res.scalars().all()}
    for pos, sec_id in enumerate(payload.section_ids):
        if sec_id in sections:
            sections[sec_id].position = pos
    await db.commit()
    ordered = sorted(sections.values(), key=lambda s: s.position)
    return ordered


@router.post("/lessons/{lesson_id}/resources", response_model=LessonResourceOut, status_code=status.HTTP_201_CREATED)
async def add_lesson_resource(
    lesson_id: int,
    payload: LessonResourceCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(select(Lesson).where(Lesson.id == lesson_id))
    if not res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")
    resource = LessonResource(lesson_id=lesson_id, **payload.model_dump())
    db.add(resource)
    await db.commit()
    await db.refresh(resource)
    return resource

