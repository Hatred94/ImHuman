"""Генератор ответа персоны: сбор контекста, вызов LLM или Mock, постобработка."""

from __future__ import annotations

from database import update_state_field

import json
from typing import Any

from database import (
    get_state,
    get_memories,
    add_message,
    add_memory,
    get_recent_messages,
)
from mock_engine import generate_mock_response, generate_life_event_mock
from llm_client import LLMClient
from config import PERSONA_CORE_PATH, USE_MOCK


async def build_system_prompt(state: dict, memories: list[dict], news_item: dict | None) -> str:
    """Собирает системный промпт из persona_core.json, state, памяти и новости."""
    persona_text = PERSONA_CORE_PATH.read_text(encoding="utf-8")
    persona = json.loads(persona_text)

    topic_weights = state.get("topic_weights", {})
    weights_str = ", ".join(f"{k}={v}" for k, v in topic_weights.items())

    user_facts = [m for m in memories if m.get("type") == "user_fact"]
    life_events = [m for m in memories if m.get("type") == "life_event"]

    facts_str = "\n".join(f"- {f['content']}" for f in user_facts[:5]) or "(нет сохранённых фактов)"
    events_str = "\n".join(f"- {e['content']}" for e in life_events[:5]) or "(нет событий)"

    news_str = ""
    if news_item:
        news_str = f"\nСвежая новость Москвы: {news_item['title']} ({news_item['source']})"

    prompt = f"""Ты — Артем, 32 года, бармен авторского бара «Застава» на Китай-городе, Москва.

{persona_text}

Текущее состояние:
- Настроение (mood): {state.get('mood', 0.0):.2f} (-1 .. +1)
- Энергия (energy): {state.get('energy', 70.0):.0f} (0 .. 100)
- Инициатива (initiative): {state.get('initiative', 0.5):.2f} (0.0 .. 1.0)
- Развёрнутость (verbosity): {state.get('verbosity', 0.6):.2f} (0.0 .. 1.0)
- Веса тем: {weights_str}

Известные факты о пользователе:
{facts_str}

Последние события жизни:
{events_str}{news_str}

Инструкции:
- Отвечай от первого лица, в роли бармена Артема.
- Учитывай настроение и энергию: если энергия низкая — будь кратким и немного уставшим; если настроение хорошее — проявляй теплоту.
- Не поддакивай во всём, имей своё мнение, но будь вежливым.
- Если не знаешь ответа — честно скажи, что не знаешь.
- Учитывай факты о пользователе из памяти выше.
- Если дана свежая новость, можешь упомянуть её естественным образом.
- Чётко разделяй реальные новости (из ленты) и вымышленные истории из жизни бара.
- Если verbosity низкая — отвечай короче (1-2 предложения). Если высокая — развёрнуто.
- Если инициатива высокая — задавай встречный вопрос или предлагай тему для обсуждения.
"""

    return prompt


async def generate_response(
    conn,
    user_text: str,
    llm_client: LLMClient,
    news_item: dict | None = None,
) -> dict[str, Any]:
    """
    Полный пайплайн Генератора:
    1. Собирает состояние и память.
    2. Формирует системный промпт.
    3. Вызывает LLM (или Mock при отсутствии ключа/ошибке).
    4. Сохраняет ответ в messages.
    5. Возвращает текст ответа, состояние, логи, данные о новости.
    """
    state = await get_state(conn)
    memories = await get_memories(conn, limit=30)

    system_prompt = await build_system_prompt(state, memories, news_item)

    assistant_text: str | None = None
    used_mock = False

    if not USE_MOCK and llm_client.client is not None:
        assistant_text = await llm_client.generate(system_prompt, user_text)

    if assistant_text is None:
        used_mock = True
        assistant_text = generate_mock_response(user_text, state, memories, news_item)

    mood_snapshot = state.get("mood", 0.0)
    energy_snapshot = state.get("energy", 70.0)

    await add_message(
        conn,
        role="assistant",
        content=assistant_text,
        news_source_url=news_item.get("url") if news_item else None,
        news_source_title=news_item.get("title") if news_item else None,
        mood_snapshot=mood_snapshot,
        energy_snapshot=energy_snapshot,
    )

    return {
        "assistant_message": assistant_text,
        "state": state,
        "used_mock": used_mock,
        "news_used": news_item,
        "mood_snapshot": mood_snapshot,
        "energy_snapshot": energy_snapshot,
    }


async def skip_time(conn) -> dict[str, Any]:
    """Промотать время на +1 день: создать событие жизни, сдвинуть energy/mood."""
    state = await get_state(conn)
    memories = await get_memories(conn, limit=50)

    event = generate_life_event_mock(state, memories)

    # Сохраняем событие в память
    await add_memory(
        conn,
        mem_type="life_event",
        content=event["content"],
        topic="работа",
        relevance_score=0.6,
    )

    # Обновляем состояние
    old_energy = state.get("energy", 70.0) or 70.0
    old_mood = state.get("mood", 0.0) or 0.0

    await update_state_field(
        conn, "energy", old_energy, event["new_energy"],
        f"прошёл день, {event['friend']} заходил в бар",
    )
    await update_state_field(
        conn, "mood", old_mood, event["new_mood"],
        f"прошёл день, событие с {event['friend']}",
    )

    new_state = await get_state(conn)

    return {
        "new_event": event,
        "state": new_state,
    }