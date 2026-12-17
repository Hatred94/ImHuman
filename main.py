"""Точка входа: FastAPI приложение, инициализация БД, роутеры, статика."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from database import init_db
from routers import chat as chat_router
from routers import state as state_router
from routers import news as news_router
from config import APP_HOST, APP_PORT, USE_MOCK

app = FastAPI(title="imHuman — Живой собеседник (бармен, Китай-город)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router.router, prefix="/api")
app.include_router(state_router.router, prefix="/api")
app.include_router(news_router.router, prefix="/api")

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.on_event("startup")
async def on_startup() -> None:
    await init_db()
    mode = "MOCK" if USE_MOCK else "LLM API"
    print(f"[imHuman] Started in {mode} mode. API at http://{APP_HOST}:{APP_PORT}")


@app.get("/api/health")
async def health():
    return {"status": "ok", "llm_mode": "mock" if USE_MOCK else "api"}


@app.get("/")
async def index():
    return FileResponse("static/index.html")


def main() -> None:
    import uvicorn

    uvicorn.run(app, host=APP_HOST, port=APP_PORT)