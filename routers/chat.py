from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from database import get_db, add_message, get_recent_messages, reset_adaptation
from analyzer import analyze_message
from generator import generate_response, skip_time
from news_service import fetch_news
from models import ChatRequest, ChatResponse, FeedbackRequest, TimeSkipResponse, ResetResponse
from llm_client import LLMClient
from config import USE_MOCK

router = APIRouter()

# Singleton LLM-клиент (создаётся один раз при импорте модуля)
llm_client = LLMClient()


async def get_conn():
    conn = await get_db()
    try:
        yield conn
    finally:
        await conn.close()


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(
    req: ChatRequest,
    conn=Depends(get_conn),
):
    """Основной пайплайн: сохранить пользовательское сообщение → Analyzer → Generator → вернуть ответ."""
    # 1. Сохраняем сообщение пользователя
    await add_message(conn, "user", req.message)

    # 2. Analyzer — адаптация параметров, извлечение фактов, логи
    await analyze_message(conn, req.message)

    # 3. Новости — берём одну свежую, если есть инициатива или тема совпадает
    news_items = await fetch_news()
    news_item = news_items[0] if news_items else None

    # 4. Generator — LLM или Mock
    result = await generate_response(conn, req.message, llm_client, news_item)

    return ChatResponse(**result)


@router.post("/feedback")
async def feedback_endpoint(
    req: FeedbackRequest,
    conn=Depends(get_conn),
):
    """Быстрая обратная связь под ответом персоны: меняет verbosity/initiative."""
    state = await get_db_state(conn)

    text_lower = req.feedback.lower()
    logs = []

    if req.feedback in ("shorter", "короче"):
        old = state["verbosity"]
        new = max(0.0, old - 0.2)
        await update_state_field_db(conn, "verbosity", old, new, "пользователь нажал 'Короче'")
    elif req.feedback in ("longer", "подробнее"):
        old = state["verbosity"]
        new = min(1.0, old + 0.2)
        await update_state_field_db(conn, "verbosity", old, new, "пользователь нажал 'Подробнее'")
    elif req.feedback in ("less_initiative", "меньше инициативы"):
        old = state["initiative"]
        new = max(0.0, old - 0.2)
        await update_state_field_db(conn, "initiative", old, new, "пользователь нажал 'Меньше инициативы'")
    elif req.feedback in ("more_initiative", "больше инициативы"):
        old = state["initiative"]
        new = min(1.0, old + 0.2)
        await update_state_field_db(conn, "initiative", old, new, "пользователь нажал 'Больше инициативы'")

    await conn.commit()
    return {"status": "ok"}


@router.post("/time/skip", response_model=TimeSkipResponse)
async def time_skip_endpoint(conn=Depends(get_conn)):
    """Промотать время на +1 день: новое событие жизни, сдвиг mood/energy."""
    result = await skip_time(conn)
    return TimeSkipResponse(**result)


@router.post("/reset", response_model=ResetResponse)
async def reset_endpoint(conn=Depends(get_conn)):
    """Сброс параметров, памяти и логов. История сообщений сохраняется."""
    await reset_adaptation(conn)
    return ResetResponse(status="reset_ok")


async def get_db_state(conn):
    from database import get_state
    return await get_state(conn)


@router.get("/messages", response_model=list)
async def get_messages_endpoint(conn=Depends(get_conn)):
    """Возвращает историю сообщений из БД для сохранения после перезагрузки страницы."""
    messages = await get_recent_messages(conn, limit=50)
    return messages


async def update_state_field_db(conn, parameter, old_value, new_value, reason):
    from database import update_state_field
    await update_state_field(conn, parameter, old_value, new_value, reason)