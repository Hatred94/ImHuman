"""Pydantic v2 схемы для API-запросов и ответов."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    assistant_message: str
    state: dict
    used_mock: bool
    news_used: dict | None = None
    mood_snapshot: float
    energy_snapshot: float


class FeedbackRequest(BaseModel):
    message_id: int
    feedback: str  # shorter | longer | less_initiative | more_initiative


class StateResponse(BaseModel):
    mood: float
    energy: float
    initiative: float
    verbosity: float
    topic_weights: dict
    updated_at: str


class LogEntry(BaseModel):
    parameter: str
    old_value: str | None
    new_value: str | None
    reason: str
    created_at: str


class MemoryItem(BaseModel):
    id: int
    type: str
    content: str
    topic: str | None
    created_at: str
    relevance_score: float


class NewsItem(BaseModel):
    title: str
    url: str
    source: str
    published_at: str = ""


class TimeSkipResponse(BaseModel):
    new_event: dict
    state: dict


class ResetResponse(BaseModel):
    status: str