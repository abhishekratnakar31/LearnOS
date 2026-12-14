import hashlib
import logging
import re
from typing import Any

from bs4 import BeautifulSoup
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.curriculum import SourceCache

logger = logging.getLogger(__name__)
settings = get_settings()

GITHUB_DOC_MAP: dict[str, tuple[str, str]] = {
    "event-loop": ("Node.js Event Loop Docs", "https://raw.githubusercontent.com/nodejs/node/main/doc/api/events.md"),
    "http": ("Node.js HTTP Docs", "https://raw.githubusercontent.com/nodejs/node/main/doc/api/http.md"),
    "node": ("Node.js Overview Docs", "https://raw.githubusercontent.com/nodejs/node/main/doc/api/synopsis.md"),
    "jsx": ("React JSX Docs", "https://raw.githubusercontent.com/reactjs/react.dev/main/src/content/learn/writing-markup-with-jsx.md"),
    "useref": ("React useRef Docs", "https://raw.githubusercontent.com/reactjs/react.dev/main/src/content/reference/react/useRef.md"),
    "usememo": ("React useMemo Docs", "https://raw.githubusercontent.com/reactjs/react.dev/main/src/content/reference/react/useMemo.md"),
    "usereducer": ("React useReducer Docs", "https://raw.githubusercontent.com/reactjs/react.dev/main/src/content/reference/react/useReducer.md"),
}


async def fetch_mdn_docs(query: str) -> list[dict[str, str]]:
    """Fetch top MDN Web Docs matches (no API key required)."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://developer.mozilla.org/api/v1/search",
                params={"q": query, "locale": "en-US"},
            )
            if resp.status_code != 200:
                return []
            docs = resp.json().get("documents", [])[:3]
            return [
                {
                    "title": d.get("title", "MDN Reference"),
                    "url": f"https://developer.mozilla.org{d.get('mdn_url', '')}",
                    "source_name": "MDN Web Docs",
                    "resource_type": "documentation",
                    "description": (d.get("summary") or "")[:300],
                }
                for d in docs
                if d.get("mdn_url")
            ]
    except Exception as exc:
        logger.debug("MDN fetch failed: %s", exc)
        return []


async def fetch_github_official_docs(topic_slug: str, topic_name: str) -> list[dict[str, str]]:
    """Fetch raw Markdown from official Node.js / React GitHub repos (no API key required)."""
    haystack = f"{topic_slug} {topic_name}".lower()
    matched = [val for key, val in GITHUB_DOC_MAP.items() if key in haystack]
    if not matched:
        return []

    title, raw_url = matched[0]
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(raw_url)
            if resp.status_code != 200:
                return []
            excerpt = resp.text[:4000]
            return [
                {
                    "title": title,
                    "url": raw_url.replace("raw.githubusercontent.com", "github.com").replace("/main/", "/blob/main/"),
                    "source_name": "Official GitHub Docs",
                    "resource_type": "documentation",
                    "description": excerpt,
                }
            ]
    except Exception as exc:
        logger.debug("GitHub docs fetch failed: %s", exc)
        return []


async def fetch_tavily_resources(subject_name: str, topic_name: str) -> list[dict[str, str]]:
    """Search official docs, GeeksforGeeks, and engineering tutorials across the web via Tavily (requires TAVILY_API_KEY)."""
    if not settings.TAVILY_API_KEY:
        return []
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": settings.TAVILY_API_KEY,
                    "query": f"{subject_name} {topic_name} official documentation tutorial examples",
                    "search_depth": "basic",
                    "max_results": 4,
                },
            )
            if resp.status_code != 200:
                return []
            results = resp.json().get("results", [])
            return [
                {
                    "title": r.get("title", "External Tutorial"),
                    "url": r.get("url", ""),
                    "source_name": "Web / Official Docs",
                    "resource_type": "article",
                    "description": (r.get("content") or "")[:600],
                }
                for r in results
                if r.get("url")
            ]
    except Exception as exc:
        logger.debug("Tavily fetch failed: %s", exc)
        return []


async def fetch_youtube_videos(subject_name: str, topic_name: str) -> list[dict[str, str]]:
    """Fetch top 3 tutorial videos via YouTube Data API v3 (requires YOUTUBE_API_KEY)."""
    if not settings.YOUTUBE_API_KEY:
        return []
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://www.googleapis.com/youtube/v3/search",
                params={
                    "part": "snippet",
                    "type": "video",
                    "maxResults": 3,
                    "q": f"{subject_name} {topic_name} tutorial",
                    "key": settings.YOUTUBE_API_KEY,
                },
            )
            if resp.status_code != 200:
                return []
            items: list[dict[str, Any]] = resp.json().get("items", [])
            out = []
            for item in items:
                vid_id = item.get("id", {}).get("videoId")
                snippet = item.get("snippet", {})
                if vid_id:
                    out.append(
                        {
                            "title": snippet.get("title", "YouTube Tutorial"),
                            "url": f"https://www.youtube.com/watch?v={vid_id}",
                            "source_name": snippet.get("channelTitle", "YouTube"),
                            "resource_type": "video",
                            "description": (snippet.get("description") or "")[:300],
                        }
                    )
            return out
    except Exception as exc:
        logger.debug("YouTube fetch failed: %s", exc)
        return []


async def scrape_url_with_cache(
    db: AsyncSession,
    url: str,
    source_type: str = "web",
) -> str:
    """Fetch a webpage, extract readable text via BeautifulSoup, and cache in source_cache."""
    cached = (await db.execute(select(SourceCache).where(SourceCache.url == url))).scalar_one_or_none()
    if cached and cached.extracted_markdown:
        return cached.extracted_markdown

    try:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "LearnOS-Bot/2.0"})
            if resp.status_code != 200 or "text/html" not in resp.headers.get("content-type", ""):
                return ""
            soup = BeautifulSoup(resp.text, "html.parser")
            for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()
            text = soup.get_text(separator="\n")
            lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
            cleaned = "\n".join(ln for ln in lines if len(ln) > 20)[:6000]
            if not cleaned:
                return ""

            digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
            async with db.begin_nested():
                if cached:
                    cached.extracted_markdown = cleaned
                    cached.content_hash = digest
                else:
                    db.add(
                        SourceCache(
                            url=url[:500],
                            content_hash=digest,
                            source_type=source_type,
                            extracted_markdown=cleaned,
                        )
                    )
            return cleaned
    except Exception as exc:
        logger.debug("Scrape failed for %s: %s", url, exc)
        return ""

