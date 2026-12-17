from __future__ import annotations

from fastapi import APIRouter

from news_service import fetch_news
from models import NewsItem

router = APIRouter()


@router.get("/news", response_model=list[NewsItem])
async def get_news_endpoint():
    items = await fetch_news()
    return [NewsItem(**i) for i in items]


@router.post("/news/refresh", response_model=dict)
async def refresh_news_endpoint():
    items = await fetch_news(force=True)
    return {"status": "refreshed", "count": len(items)}