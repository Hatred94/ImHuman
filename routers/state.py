from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from database import get_db, get_state, get_adaptation_logs, get_memories
from models import StateResponse, LogEntry, MemoryItem

router = APIRouter()


async def get_conn():
    conn = await get_db()
    try:
        yield conn
    finally:
        await conn.close()


@router.get("/state", response_model=StateResponse)
async def get_state_endpoint(conn=Depends(get_conn)):
    state = await get_state(conn)
    return StateResponse(**state)


@router.get("/logs", response_model=list[LogEntry])
async def get_logs_endpoint(
    conn=Depends(get_conn),
    limit: int = Query(50, ge=1, le=200),
):
    logs = await get_adaptation_logs(conn, limit=limit)
    return [LogEntry(**l) for l in logs]


@router.get("/memories", response_model=list[MemoryItem])
async def get_memories_endpoint(
    conn=Depends(get_conn),
    mem_type: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
):
    memories = await get_memories(conn, mem_type=mem_type, limit=limit)
    return [MemoryItem(**m) for m in memories]