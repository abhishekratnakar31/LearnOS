import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import httpx
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.curriculum import LessonResource

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()


async def check_dead_resource_links() -> None:
    """Weekly cron job: verify external lesson_resources URLs and log unreachable ones."""
    async with AsyncSessionLocal() as db:
        res = await db.execute(select(LessonResource).limit(100))
        resources = res.scalars().all()
        broken = 0
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            for item in resources:
                try:
                    resp = await client.head(item.url)
                    if resp.status_code >= 400:
                        broken += 1
                except Exception:
                    broken += 1
        logger.info("Cron link check completed: %d/%d unreachable", broken, len(resources))


def start_cron_scheduler() -> None:
    if not scheduler.running:
        scheduler.add_job(
            check_dead_resource_links,
            trigger="interval",
            days=7,
            id="weekly_dead_link_check",
            replace_existing=True,
        )
        scheduler.start()
        logger.info("APScheduler cron jobs started.")


def stop_cron_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)

