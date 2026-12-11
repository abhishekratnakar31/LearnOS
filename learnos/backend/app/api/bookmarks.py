from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.curriculum import Lesson, Module, Topic
from app.models.progress import Bookmark
from app.models.user import User
from app.schemas.progress import BookmarkCreate, BookmarkOut

router = APIRouter(tags=["Bookmarks"])


@router.get("/bookmarks", response_model=list[BookmarkOut])
async def list_bookmarks(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(Bookmark)
        .where(Bookmark.user_id == current_user.id)
        .options(
            selectinload(Bookmark.topic).selectinload(Topic.module).selectinload(Module.subject),
            selectinload(Bookmark.lesson),
            selectinload(Bookmark.question),
        )
        .order_by(Bookmark.created_at.desc())
    )
    bookmarks = res.scalars().all()
    out: list[BookmarkOut] = []
    for bm in bookmarks:
        title = "Bookmark"
        href = "/dashboard"
        if bm.lesson:
            title = bm.lesson.title
            href = f"/learn/{bm.lesson.id}"
        elif bm.topic and bm.topic.module and bm.topic.module.subject:
            title = bm.topic.name
            href = f"/subjects/{bm.topic.module.subject.slug}/topics/{bm.topic.slug}"
        elif bm.question:
            title = bm.question.question_text[:80]
            href = f"/practice/{bm.question.topic_id}"
        out.append(
            BookmarkOut(
                id=bm.id,
                topic_id=bm.topic_id,
                lesson_id=bm.lesson_id,
                question_id=bm.question_id,
                created_at=bm.created_at,
                title=title,
                href=href,
            )
        )
    return out


@router.post("/bookmarks", response_model=BookmarkOut, status_code=status.HTTP_201_CREATED)
async def create_bookmark(
    payload: BookmarkCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not any([payload.topic_id, payload.lesson_id, payload.question_id]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide topic_id, lesson_id, or question_id",
        )

    existing_stmt = select(Bookmark).where(
        Bookmark.user_id == current_user.id,
        Bookmark.topic_id == payload.topic_id,
        Bookmark.lesson_id == payload.lesson_id,
        Bookmark.question_id == payload.question_id,
    )
    existing = (await db.execute(existing_stmt)).scalar_one_or_none()
    if existing:
        return BookmarkOut(
            id=existing.id,
            topic_id=existing.topic_id,
            lesson_id=existing.lesson_id,
            question_id=existing.question_id,
            created_at=existing.created_at,
        )

    bm = Bookmark(
        user_id=current_user.id,
        topic_id=payload.topic_id,
        lesson_id=payload.lesson_id,
        question_id=payload.question_id,
    )
    db.add(bm)
    await db.commit()
    await db.refresh(bm)
    return BookmarkOut(
        id=bm.id,
        topic_id=bm.topic_id,
        lesson_id=bm.lesson_id,
        question_id=bm.question_id,
        created_at=bm.created_at,
    )


@router.delete("/bookmarks/{bookmark_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bookmark(
    bookmark_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(Bookmark).where(Bookmark.id == bookmark_id, Bookmark.user_id == current_user.id)
    )
    bm = res.scalar_one_or_none()
    if not bm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bookmark not found")
    await db.delete(bm)
    await db.commit()
    return None

