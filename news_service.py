"""Сервис новостей Москвы: парсинг RSS (feedparser + httpx), кэш, резервный набор."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx
import feedparser

from config import RSS_FEEDS, FALLBACK_NEWS, RSS_CACHE_TTL

_cache: dict[str, Any] = {"data": [], "fetched_at": 0.0}


async def fetch_news(force: bool = False) -> list[dict[str, str]]:
    """Возвращает список новостей Москвы. Использует кэш, при сбое сети — резерв."""
    now = time.time()
    if not force and _cache["data"] and (now - _cache["fetched_at"]) < RSS_CACHE_TTL:
        return _cache["data"]

    news_items: list[dict[str, str]] = []

    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        for feed in RSS_FEEDS:
            try:
                resp = await client.get(feed["url"], headers={"User-Agent": "imHuman-bot/1.0"})
                resp.raise_for_status()
                parsed = feedparser.parse(resp.text)
                for entry in parsed.entries[:3]:
                    news_items.append({
                        "title": entry.get("title", "Без заголовка"),
                        "url": entry.get("link", ""),
                        "source": feed["source"],
                        "published_at": entry.get("published", ""),
                    })
            except Exception:
                continue

    if not news_items:
        news_items = list(FALLBACK_NEWS)
    else:
        # Добавим пара из резерва, если мало реальных
        while len(news_items) < 3 and FALLBACK_NEWS:
            news_items.append(FALLBACK_NEWS[len(news_items) % len(FALLBACK_NEWS)])

    _cache["data"] = news_items[:10]
    _cache["fetched_at"] = now
    return _cache["data"]