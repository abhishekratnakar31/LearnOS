import asyncio
import json
import logging
import re
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

OPENROUTER_FREE_FALLBACKS = [
    "qwen/qwen-2.5-72b-instruct:free",
    "google/gemma-3-27b-it:free",
    "openrouter/free",
]


def _extract_json_block(text: str) -> Any:
    """Parse JSON from raw text, stripping optional markdown code fences or prose."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        obj_match = re.search(r"\{[\s\S]*\}", cleaned)
        if obj_match:
            return json.loads(obj_match.group(0))
        raise


async def generate_json(prompt: str, temperature: float = 0.3) -> dict[str, Any]:
    """
    Call OpenRouter primary model with automatic fallback to free models,
    then Gemini / Groq if configured.
    """
    if settings.OPENROUTER_API_KEY:
        candidate_models = list(
            dict.fromkeys([settings.OPENROUTER_MODEL or "meta-llama/llama-3.3-70b-instruct:free", *OPENROUTER_FREE_FALLBACKS])
        )
        async with httpx.AsyncClient(timeout=60.0) as client:
            for model_id in candidate_models:
                try:
                    resp = await client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={
                            "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                            "HTTP-Referer": "http://localhost:3000",
                            "X-Title": "LearnOS",
                        },
                        json={
                            "model": model_id,
                            "temperature": temperature,
                            "response_format": {"type": "json_object"},
                            "messages": [{"role": "user", "content": prompt}],
                        },
                    )
                    if resp.status_code == 429:
                        await asyncio.sleep(1.5)
                        resp = await client.post(
                            "https://openrouter.ai/api/v1/chat/completions",
                            headers={
                                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                                "HTTP-Referer": "http://localhost:3000",
                                "X-Title": "LearnOS",
                            },
                            json={
                                "model": model_id,
                                "temperature": temperature,
                                "messages": [{"role": "user", "content": prompt}],
                            },
                        )
                    if resp.status_code == 400:
                        # Some free OpenRouter providers reject response_format; retry without it
                        resp = await client.post(
                            "https://openrouter.ai/api/v1/chat/completions",
                            headers={
                                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                                "HTTP-Referer": "http://localhost:3000",
                                "X-Title": "LearnOS",
                            },
                            json={
                                "model": model_id,
                                "temperature": temperature,
                                "messages": [{"role": "user", "content": prompt}],
                            },
                        )
                    if resp.status_code == 200:
                        text = resp.json()["choices"][0]["message"]["content"]
                        return _extract_json_block(text)
                    logger.warning("OpenRouter (%s) error %s: %s", model_id, resp.status_code, resp.text[:200])
                except Exception as exc:
                    logger.warning("OpenRouter (%s) failed: %s", model_id, exc)

    if settings.GEMINI_API_KEY:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={settings.GEMINI_API_KEY}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return _extract_json_block(text)
            logger.warning("Gemini API error %s: %s", resp.status_code, resp.text[:300])

    if settings.GROQ_API_KEY:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
                json={
                    "model": "llama-3.3-70b-versatile",
                    "temperature": temperature,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            if resp.status_code == 200:
                text = resp.json()["choices"][0]["message"]["content"]
                return _extract_json_block(text)
            logger.warning("Groq API error %s: %s", resp.status_code, resp.text[:300])

    raise RuntimeError(
        "No working LLM API key configured. Set OPENROUTER_API_KEY (or GEMINI_API_KEY / GROQ_API_KEY) in .env."
    )
