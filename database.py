"""Работа с SQLite через aiosqlite: инициализация схемы, сессия, helper-запросы."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite

from config import DB_PATH, INITIAL_STATE


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def init_db() -> None:
    """Создаёт таблицы, если их ещё нет, и заполняет начальные значения."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(str(DB_PATH)) as db:
        await db.execute("PRAGMA journal_mode=WAL")

        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                mood REAL NOT NULL DEFAULT 0.0,
                energy REAL NOT NULL DEFAULT 70.0,
                initiative REAL NOT NULL DEFAULT 0.5,
                verbosity REAL NOT NULL DEFAULT 0.6,
                topic_weights TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT NOT NULL
            )
            """
        )

        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL CHECK (type IN ('user_fact', 'life_event')),
                content TEXT NOT NULL,
                topic TEXT,
                created_at TEXT NOT NULL,
                relevance_score REAL NOT NULL DEFAULT 0.5,
                source_message_id INTEGER
            )
            """
        )

        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS adaptation_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                parameter TEXT NOT NULL,
                old_value TEXT,
                new_value TEXT,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                news_source_url TEXT,
                news_source_title TEXT,
                mood_snapshot REAL,
                energy_snapshot REAL,
                created_at TEXT NOT NULL
            )
            """
        )

        await db.commit()

        cursor = await db.execute("SELECT COUNT(*) FROM state")
        count = (await cursor.fetchone())[0]
        if count == 0:
            topic_weights_json = json.dumps(INITIAL_STATE["topic_weights"], ensure_ascii=False)
            await db.execute(
                """
                INSERT INTO state (id, mood, energy, initiative, verbosity, topic_weights, updated_at)
                VALUES (1, ?, ?, ?, ?, ?, ?)
                """,
                (
                    INITIAL_STATE["mood"],
                    INITIAL_STATE["energy"],
                    INITIAL_STATE["initiative"],
                    INITIAL_STATE["verbosity"],
                    topic_weights_json,
                    _now_iso(),
                ),
            )

            start_events = [
                (
                    "life_event",
                    "Открыл бар 'Застава' на Китай-городе полгода назад. Первые постоянные гости уже появляются.",
                    "работа",
                    0.8,
                    None,
                ),
                (
                    "life_event",
                    "Маша принесла рецепт новой настойки на клюкве и душице — попробуем на следующей смене.",
                    "коктейли",
                    0.7,
                    None,
                ),
                (
                    "life_event",
                    "Дима заходил после репетиции в джазовом клубе, сказал, что интерьер бара напоминает ему старый Нью-Йорк.",
                    "музыка",
                    0.6,
                    None,
                ),
                (
                    "life_event",
                    "Лена из кофейни напротив посоветовала обратить внимание на новые сорта кофе из Эфиопии.",
                    "город",
                    0.5,
                    None,
                ),
            ]
            for row in start_events:
                await db.execute(
                    """
                    INSERT INTO memories (type, content, topic, created_at, relevance_score, source_message_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (row[0], row[1], row[2], _now_iso(), row[3], row[4]),
                )

            await db.commit()


async def get_db() -> aiosqlite.Connection:
    conn = await aiosqlite.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


async def db_execute(conn: aiosqlite.Connection, query: str, params: tuple = ()) -> sqlite3.Cursor:
    return await conn.execute(query, params)


async def db_execute_fetchone(conn: aiosqlite.Connection, query: str, params: tuple = ()) -> tuple | None:
    cursor = await conn.execute(query, params)
    return await cursor.fetchone()


async def db_execute_fetchall(conn: aiosqlite.Connection, query: str, params: tuple = ()) -> list[tuple]:
    cursor = await conn.execute(query, params)
    return await cursor.fetchall()


async def get_state(conn: aiosqlite.Connection) -> dict[str, Any]:
    cursor = await db_execute_fetchone(
        conn,
        "SELECT mood, energy, initiative, verbosity, topic_weights, updated_at FROM state WHERE id = 1",
    )
    if cursor is None:
        raise RuntimeError("State row not found")
    return {
        "mood": cursor[0],
        "energy": cursor[1],
        "initiative": cursor[2],
        "verbosity": cursor[3],
        "topic_weights": json.loads(cursor[4]) if cursor[4] else {},
        "updated_at": cursor[5],
    }


async def update_state_field(
    conn: aiosqlite.Connection,
    parameter: str,
    old_value: Any,
    new_value: Any,
    reason: str,
) -> None:
    now = _now_iso()
    await db_execute(
        conn,
        f"UPDATE state SET {parameter} = ?, updated_at = ? WHERE id = 1",
        (new_value, now),
    )
    await db_execute(
        conn,
        "INSERT INTO adaptation_logs (parameter, old_value, new_value, reason, created_at) VALUES (?, ?, ?, ?, ?)",
        (
            parameter,
            json.dumps(old_value, ensure_ascii=False) if not isinstance(old_value, str) else old_value,
            json.dumps(new_value, ensure_ascii=False) if not isinstance(new_value, str) else new_value,
            reason,
            now,
        ),
    )
    await conn.commit()


async def update_topic_weight(
    conn: aiosqlite.Connection,
    topic: str,
    old_weight: float,
    new_weight: float,
    reason: str,
) -> None:
    state = await get_state(conn)
    weights = state.get("topic_weights", {})
    old_weights = dict(weights)
    weights[topic] = max(0.0, min(1.0, new_weight))
    await db_execute(
        conn,
        "UPDATE state SET topic_weights = ?, updated_at = ? WHERE id = 1",
        (json.dumps(weights, ensure_ascii=False), _now_iso()),
    )
    await db_execute(
        conn,
        "INSERT INTO adaptation_logs (parameter, old_value, new_value, reason, created_at) VALUES (?, ?, ?, ?, ?)",
        (
            f"topic_weights.{topic}",
            json.dumps(old_weights, ensure_ascii=False),
            json.dumps(weights, ensure_ascii=False),
            reason,
            _now_iso(),
        ),
    )
    await conn.commit()


async def add_memory(
    conn: aiosqlite.Connection,
    mem_type: str,
    content: str,
    topic: str | None = None,
    relevance_score: float = 0.5,
    source_message_id: int | None = None,
) -> int:
    cursor = await db_execute(
        conn,
        "INSERT INTO memories (type, content, topic, created_at, relevance_score, source_message_id) VALUES (?, ?, ?, ?, ?, ?)",
        (mem_type, content, topic, _now_iso(), relevance_score, source_message_id),
    )
    await conn.commit()
    return cursor.lastrowid


async def get_memories(
    conn: aiosqlite.Connection,
    mem_type: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    if mem_type:
        cursor = await db_execute_fetchall(
            conn,
            "SELECT id, type, content, topic, created_at, relevance_score FROM memories WHERE type = ? ORDER BY created_at DESC LIMIT ?",
            (mem_type, limit),
        )
    else:
        cursor = await db_execute_fetchall(
            conn,
            "SELECT id, type, content, topic, created_at, relevance_score FROM memories ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
    return [
        {
            "id": row[0],
            "type": row[1],
            "content": row[2],
            "topic": row[3],
            "created_at": row[4],
            "relevance_score": row[5],
        }
        for row in cursor
    ]


async def clear_memories(conn: aiosqlite.Connection) -> None:
    await db_execute(conn, "DELETE FROM memories")
    await conn.commit()


async def get_adaptation_logs(conn: aiosqlite.Connection, limit: int = 50) -> list[dict[str, Any]]:
    cursor = await db_execute_fetchall(
        conn,
        "SELECT parameter, old_value, new_value, reason, created_at FROM adaptation_logs ORDER BY created_at DESC LIMIT ?",
        (limit,),
    )
    return [
        {
            "parameter": row[0],
            "old_value": row[1],
            "new_value": row[2],
            "reason": row[3],
            "created_at": row[4],
        }
        for row in cursor
    ]


async def clear_adaptation_logs(conn: aiosqlite.Connection) -> None:
    await db_execute(conn, "DELETE FROM adaptation_logs")
    await conn.commit()


async def add_message(
    conn: aiosqlite.Connection,
    role: str,
    content: str,
    news_source_url: str | None = None,
    news_source_title: str | None = None,
    mood_snapshot: float | None = None,
    energy_snapshot: float | None = None,
) -> int:
    cursor = await db_execute(
        conn,
        "INSERT INTO messages (role, content, news_source_url, news_source_title, mood_snapshot, energy_snapshot, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (role, content, news_source_url, news_source_title, mood_snapshot, energy_snapshot, _now_iso()),
    )
    await conn.commit()
    return cursor.lastrowid


async def get_recent_messages(conn: aiosqlite.Connection, limit: int = 30) -> list[dict[str, Any]]:
    cursor = await db_execute_fetchall(
        conn,
        "SELECT id, role, content, news_source_url, news_source_title, mood_snapshot, energy_snapshot, created_at FROM messages ORDER BY created_at DESC LIMIT ?",
        (limit,),
    )
    return [
        {
            "id": row[0],
            "role": row[1],
            "content": row[2],
            "news_source_url": row[3],
            "news_source_title": row[4],
            "mood_snapshot": row[5],
            "energy_snapshot": row[6],
            "created_at": row[7],
        }
        for row in cursor
    ]


async def reset_adaptation(conn: aiosqlite.Connection) -> None:
    from config import INITIAL_STATE

    topic_weights_json = json.dumps(INITIAL_STATE["topic_weights"], ensure_ascii=False)
    await db_execute(
        conn,
        "UPDATE state SET mood = ?, energy = ?, initiative = ?, verbosity = ?, topic_weights = ?, updated_at = ? WHERE id = 1",
        (
            INITIAL_STATE["mood"],
            INITIAL_STATE["energy"],
            INITIAL_STATE["initiative"],
            INITIAL_STATE["verbosity"],
            topic_weights_json,
            _now_iso(),
        ),
    )
    await clear_memories(conn)
    await clear_adaptation_logs(conn)

    start_events = [
        ("life_event", "Открыл бар 'Застава' на Китай-городе полгода назад. Первые постоянные гости уже появляются.", "работа", 0.8),
        ("life_event", "Маша принесла рецепт новой настойки на клюкве и душице — попробуем на следующей смене.", "коктейли", 0.7),
        ("life_event", "Дима заходил после репетиции в джазовом клубе, сказал, что интерьер бара напоминает ему старый Нью-Йорк.", "музыка", 0.6),
        ("life_event", "Лена из кофейни напротив посоветовала обратить внимание на новые сорта кофе из Эфиопии.", "город", 0.5),
    ]
    for ev in start_events:
        await add_memory(conn, ev[0], ev[1], ev[2], ev[3])

    await conn.commit()