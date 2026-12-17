"""Анализатор сообщений пользователя: сентимент, факты, стиль, темы, адаптация состояния."""

from __future__ import annotations

from typing import Any

from database import (
    get_state,
    add_memory,
    update_state_field,
    update_topic_weight,
)
from mock_engine import analyze_mock


async def analyze_message(
    conn,
    user_text: str,
) -> dict[str, Any]:
    """
    Прогоняет текст пользователя через Mock-анализатор (п rules),
    применяет изменения к state, пишет логи в adaptation_logs,
    сохраняет новые факты о пользователе в memories.
    Возвращает результат анализа для последующей генерации.
    """
    state = await get_state(conn)

    analysis = analyze_mock(user_text, state, [])

    # Применяем изменения mood
    if analysis.get("updates"):
        for upd in analysis["updates"]:
            param = upd["parameter"]
            old_val = upd["old_value"]
            new_val = upd["new_value"]

            if param.startswith("topic_weights."):
                topic = param.split(".", 1)[1]
                await update_topic_weight(
                    conn, topic, old_val, new_val,
                    analysis["logs"][-1]["reason"] if analysis["logs"] else "",
                )
            else:
                await update_state_field(
                    conn, param, old_val, new_val,
                    analysis["logs"][-1]["reason"] if analysis["logs"] else "",
                )

    # Сохраняем новые факты о пользователе
    for fact in analysis.get("new_facts", []):
        await add_memory(
            conn,
            mem_type=fact["type"],
            content=fact["content"],
            topic=fact.get("topic"),
            relevance_score=fact.get("relevance_score", 0.5),
        )

    return analysis