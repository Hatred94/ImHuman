"""Конфигурация приложения: загрузка .env, пути к файлам, константы."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# --- Базовые пути ---
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"
DB_PATH = DATA_DIR / "app.db"
PERSONA_CORE_PATH = BASE_DIR / "persona_core.json"
ENV_PATH = BASE_DIR / ".env"

# --- Загрузка переменных окружения ---
load_dotenv(ENV_PATH)

# --- LLM настройки ---
LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "https://cloud.ru")
LLM_API_KEY: str | None = os.getenv("LLM_API_KEY") or None
LLM_MODEL: str = os.getenv("LLM_MODEL", "GigaChat/GigaChat-4-708B-A41")

# --- Приложение ---
APP_HOST: str = os.getenv("APP_HOST", "127.0.0.1")
APP_PORT: int = int(os.getenv("APP_PORT", "8000"))
DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"

# --- RSS настройки ---
RSS_CACHE_TTL: int = int(os.getenv("RSS_CACHE_TTL", "3600"))

# --- Является ли активным Mock-режим ---
USE_MOCK: bool = LLM_API_KEY is None or LLM_API_KEY.strip() == ""

# --- RSS-источники Москвы (стабильные, без API-ключа) ---
RSS_FEEDS: list[dict[str, str]] = [
    {
        "title": "mos.ru — новости города",
        "url": "https://www.mos.ru/rss/news/",
        "source": "mos.ru",
    },
    {
        "title": "Lenta.ru — Москва",
        "url": "https://lenta.ru/rss/moscow",
        "source": "Lenta.ru",
    },
    {
        "title": "РИА Новости — Москва",
        "url": "https://ria.ru/export/rss2/moscow/index.xml",
        "source": "РИА Новости",
    },
]

# --- Резервные новости (используются при отсутствии сети) ---
FALLBACK_NEWS: list[dict[str, str]] = [
    {
        "title": "В центре Москвы открылась новая коктейльная неделя",
        "url": "https://www.mos.ru/",
        "source": "mos.ru (резерв)",
    },
    {
        "title": "На Китай-городе проходит ярмарка московских ремёсел",
        "url": "https://www.mos.ru/",
        "source": "mos.ru (резерв)",
    },
    {
        "title": "В барах Москвы запустили сезон зимних настоек на ягодах и травах",
        "url": "https://lenta.ru/",
        "source": "Lenta.ru (резерв)",
    },
    {
        "title": "Жители Центрального округа обсуждают благоустройство улиц Clean Ponds",
        "url": "https://ria.ru/",
        "source": "РИА Новости (резерв)",
    },
    {
        "title": "В кофейнях Китай-города появились новые сорти кофе из Бразилии и Эфиопии",
        "url": "https://lenta.ru/",
        "source": "Lenta.ru (резерв)",
    },
]

# --- Начальные параметры состояния ---
INITIAL_STATE: dict = {
    "mood": 0.0,
    "energy": 70.0,
    "initiative": 0.5,
    "verbosity": 0.6,
    "topic_weights": {
        "город": 0.8,
        "коктейли": 0.7,
        "музыка": 0.6,
        "работа": 0.7,
        "кино_книги": 0.5,
        "психология": 0.5,
    },
}

# --- Границы параметров ---
MOOD_MIN: float = -1.0
MOOD_MAX: float = 1.0
ENERGY_MIN: float = 0.0
ENERGY_MAX: float = 100.0
INITIATIVE_MIN: float = 0.0
INITIATIVE_MAX: float = 1.0
VERBOSITY_MIN: float = 0.0
VERBOSITY_MAX: float = 1.0

# --- Шаги адаптации ---
MOOD_STEP: float = 0.15
ENERGY_STEP: float = 10.0
INITIATIVE_STEP: float = 0.2
VERBOSITY_STEP: float = 0.2
TOPIC_WEIGHT_STEP: float = 0.1