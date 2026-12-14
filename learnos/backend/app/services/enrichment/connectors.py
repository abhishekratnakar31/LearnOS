import asyncio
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

_http_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    """Return a shared connection-pooled httpx.AsyncClient for all connectors."""
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=12.0,
            follow_redirects=True,
            limits=httpx.Limits(max_connections=40, max_keepalive_connections=20),
            headers={"User-Agent": "LearnOS-Bot/2.0"},
        )
    return _http_client


async def close_http_client() -> None:
    """Close the shared HTTP connection pool on app shutdown."""
    global _http_client
    if _http_client is not None and not _http_client.is_closed:
        await _http_client.aclose()
        _http_client = None


GITHUB_DOC_MAP: dict[str, tuple[str, str]] = {
    "event-loop": ("Node.js Event Loop Docs", "https://raw.githubusercontent.com/nodejs/node/main/doc/api/events.md"),
    "http": ("Node.js HTTP Docs", "https://raw.githubusercontent.com/nodejs/node/main/doc/api/http.md"),
    "node": ("Node.js Overview Docs", "https://raw.githubusercontent.com/nodejs/node/main/doc/api/synopsis.md"),
    "jsx": ("React JSX Docs", "https://raw.githubusercontent.com/reactjs/react.dev/main/src/content/learn/writing-markup-with-jsx.md"),
    "useref": ("React useRef Docs", "https://raw.githubusercontent.com/reactjs/react.dev/main/src/content/reference/react/useRef.md"),
    "usememo": ("React useMemo Docs", "https://raw.githubusercontent.com/reactjs/react.dev/main/src/content/reference/react/useMemo.md"),
    "usereducer": ("React useReducer Docs", "https://raw.githubusercontent.com/reactjs/react.dev/main/src/content/reference/react/useReducer.md"),
}


MDN_WEB_KEYWORDS = {
    "html", "css", "javascript", "typescript", "dom", "http", "https", "web",
    "browser", "react", "nextjs", "node", "nodejs", "express", "rest",
    "cors", "fetch", "websocket", "websockets", "svg", "canvas", "aria",
    "cookie", "cookies", "localstorage", "frontend", "flexbox", "grid",
}


async def fetch_mdn_docs(query: str) -> list[dict[str, str]]:
    """Fetch top MDN Web Docs matches ONLY for web/JS/CSS/HTML/HTTP topics."""
    query_words = set(re.findall(r"[a-z0-9]+", query.lower()))
    if not (query_words & MDN_WEB_KEYWORDS):
        return []
    try:
        client = get_http_client()
        resp = await client.get(
            "https://developer.mozilla.org/api/v1/search",
            params={"q": query, "locale": "en-US"},
        )
        if resp.status_code != 200:
            return []
        stop = {"learning", "path", "getting", "started", "with", "your", "machine", "introduction", "basics", "overview", "tutorial"}
        keywords = [w for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) >= 3 and w not in stop]
        docs = resp.json().get("documents", [])[:5]
        out: list[dict[str, str]] = []
        for d in docs:
            if not d.get("mdn_url"):
                continue
            title_lower = (d.get("title") or "").lower()
            if keywords and not any(k in title_lower for k in keywords):
                continue
            out.append(
                {
                    "title": d.get("title", "MDN Reference"),
                    "url": f"https://developer.mozilla.org{d.get('mdn_url', '')}",
                    "source_name": "MDN Web Docs",
                    "resource_type": "documentation",
                    "description": (d.get("summary") or "")[:300],
                }
            )
            if len(out) >= 3:
                break
        return out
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
        client = get_http_client()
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
    """Search official docs, GeeksforGeeks, and engineering tutorials via Tavily."""
    if not settings.TAVILY_API_KEY:
        return []
    try:
        client = get_http_client()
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
    """Fetch top 3 tutorial videos via YouTube Data API v3, with a public YouTube search fallback."""
    query = f"{subject_name} {topic_name} tutorial"
    client = get_http_client()

    if settings.YOUTUBE_API_KEY:
        try:
            resp = await client.get(
                "https://www.googleapis.com/youtube/v3/search",
                params={
                    "part": "snippet",
                    "type": "video",
                    "maxResults": 3,
                    "q": query,
                    "key": settings.YOUTUBE_API_KEY,
                },
            )
            if resp.status_code == 200:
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
                if out:
                    return out
        except Exception as exc:
            logger.debug("YouTube API v3 fetch failed: %s", exc)

    # Fallback: parse video IDs + titles from YouTube search HTML when API key is missing or quota-limited
    try:
        resp = await client.get(
            "https://www.youtube.com/results",
            params={"search_query": query},
            headers={"Accept-Language": "en-US,en;q=0.9"},
        )
        if resp.status_code == 200:
            matches = re.findall(
                r'"videoRenderer":\{"videoId":"([a-zA-Z0-9_-]{11})"[\s\S]*?"title":\{"runs":\[\{"text":"([^"]+)"\}',
                resp.text,
            )
            seen: set[str] = set()
            out = []
            for vid_id, title in matches:
                if vid_id in seen:
                    continue
                seen.add(vid_id)
                out.append(
                    {
                        "title": title.encode("utf-8").decode("unicode_escape", errors="ignore")[:200],
                        "url": f"https://www.youtube.com/watch?v={vid_id}",
                        "source_name": "YouTube",
                        "resource_type": "video",
                        "description": f"YouTube tutorial for {topic_name}",
                    }
                )
                if len(out) >= 3:
                    break
            return out
    except Exception as exc:
        logger.debug("YouTube HTML fallback failed: %s", exc)
    return []


async def _fetch_and_extract_static(url: str) -> str:
    """
    Static-first HTML extraction using the shared connection pool.
    Skips browser waits; returns empty string if non-HTML or <200 chars (SPA).
    """
    try:
        client = get_http_client()
        resp = await client.get(url)
        if resp.status_code != 200 or "text/html" not in resp.headers.get("content-type", ""):
            return ""
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        text = soup.get_text(separator="\n")
        lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
        cleaned = "\n".join(ln for ln in lines if len(ln) > 20)[:6000]
        if len(cleaned) < 200:
            logger.debug("Static extract <200 chars for %s (likely JS-rendered)", url)
            return ""
        return cleaned
    except Exception as exc:
        logger.debug("Static fetch failed for %s: %s", url, exc)
        return ""


async def scrape_urls_parallel(
    db: AsyncSession,
    items: list[dict[str, str]],
) -> list[tuple[str, str]]:
    """
    Check SourceCache first, then fetch all uncached URLs concurrently via asyncio.gather,
    and persist newly scraped pages into SourceCache.
    Returns list of (title, extracted_text).
    """
    urls = [it["url"] for it in items if it.get("url")]
    if not urls:
        return []

    cached_res = await db.execute(select(SourceCache).where(SourceCache.url.in_(urls)))
    cache_map = {c.url: c.extracted_markdown for c in cached_res.scalars().all()}

    to_fetch = [it for it in items if it.get("url") and it["url"] not in cache_map]
    fetched_texts: list[str] = []
    if to_fetch:
        fetched_texts = await asyncio.gather(
            *[_fetch_and_extract_static(it["url"]) for it in to_fetch]
        )

    results: list[tuple[str, str]] = []
    for it in items:
        u = it.get("url")
        if u and u in cache_map and cache_map[u]:
            results.append((it.get("title", "Resource"), cache_map[u]))

    for it, text in zip(to_fetch, fetched_texts):
        if not text:
            continue
        url = it["url"]
        results.append((it.get("title", "Resource"), text))
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        async with db.begin_nested():
            db.add(
                SourceCache(
                    url=url[:500],
                    content_hash=digest,
                    source_type=it.get("resource_type", "web"),
                    extracted_markdown=text,
                )
            )
    return results
