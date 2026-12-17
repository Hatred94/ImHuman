"""Детерминированный Mock-движок: Анализатор + Генератор (работают без LLM_API_KEY)."""

from __future__ import annotations

import re
import random
from datetime import datetime, timezone
from typing import Any

from config import (
    MOOD_MIN, MOOD_MAX, ENERGY_MIN, ENERGY_MAX,
    INITIATIVE_MIN, INITIATIVE_MAX, VERBOSITY_MIN, VERBOSITY_MAX,
    MOOD_STEP, ENERGY_STEP, INITIATIVE_STEP, VERBOSITY_STEP, TOPIC_WEIGHT_STEP,
    FALLBACK_NEWS,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


_POSITIVE_WORDS = ["спасибо", "отлично", "хорошо", "класс", "супер", "замечательно", "рад", "нравится", "люблю"]
_NEGATIVE_WORDS = ["плохо", "устал", "злюсь", "разочарован", "ужас", "кошмар", "бесит", "не нравится", "грустно"]

_STYLE_SHORT = ["короче", "коротко", "кратко", "без воды"]
_STYLE_LONG = ["подробнее", "распрости", "больше деталей", "развёрнуто"]
_STYLE_INIT_UP = ["больше инициативы", "будь активнее", "проявляй инициативу"]
_STYLE_INIT_DOWN = ["меньше инициативы", "заткнись", "не лезь", "поменьше твоих слов"]

_TOPIC_KEYWORDS = {
    "город": ["москв", "китай-город", "центр", "улица", "район", "город"],
    "коктейли": ["коктейль", "бар", "настойк", "выпь", " напиток", "рецепт", "бармен"],
    "музыка": ["музыка", "джаз", "сакс", "концерт", "клуб", "песня", "группа"],
    "работа": ["смена", "работа", "бармен", "гость", "рабочий"],
    "кино_книги": ["кино", "фильм", "книга", "читать", "режиссёр", "актер", " актёра"],
    "психология": ["чувств", "эмоц", "псих", "страх", "тревога", "настроение", "душа"],
}


def analyze_mock(
    user_text: str,
    state: dict,
    memories: list[dict],
) -> dict[str, Any]:
    text_lower = user_text.lower()
    logs: list[dict] = []
    updates: list[dict] = []
    new_facts: list[dict] = []
    sentiment = "neutral"

    pos_count = sum(1 for w in _POSITIVE_WORDS if w in text_lower)
    neg_count = sum(1 for w in _NEGATIVE_WORDS if w in text_lower)
    if pos_count > neg_count:
        sentiment = "positive"
    elif neg_count > pos_count:
        sentiment = "negative"

    mood = state.get("mood", 0.0)
    if sentiment == "positive":
        old = mood
        mood = min(MOOD_MAX, mood + MOOD_STEP)
        logs.append({"parameter": "mood", "old_value": old, "new_value": mood,
                     "reason": "пользователь поддержал позитивным отзывом"})
        updates.append({"parameter": "mood", "old_value": old, "new_value": mood})
    elif sentiment == "negative":
        old = mood
        mood = max(MOOD_MIN, mood - MOOD_STEP)
        logs.append({"parameter": "mood", "old_value": old, "new_value": mood,
                     "reason": "пользователь выразил негатив, настроение понижено"})
        updates.append({"parameter": "mood", "old_value": old, "new_value": mood})

    name_match = re.search(r"меня звать\s+([а-яёa-z]+)|меня зовут\s+([а-яёa-z]+)|я\s+([а-яёa-z]+)", text_lower)
    if name_match:
        name = name_match.group(1) or name_match.group(2) or name_match.group(3)
        if name and len(name) > 2:
            full_name_fact = f"Пользователя зовут {name.capitalize()}"
            # Извлекаем имя для органичного обращения
            user_name = name.capitalize()
            new_facts.append({
                "type": "user_fact",
                "content": full_name_fact,
                "topic": "город",
                "relevance_score": 0.9,
                "user_name": user_name,  # Для использования в генераторе
            })

    work_match = re.search(r"я работаю\s+([^\.,;!?]+)", text_lower)
    if work_match:
        new_facts.append({
            "type": "user_fact",
            "content": f"Пользователь работает: {work_match.group(1).strip()}",
            "topic": "работа",
            "relevance_score": 0.7,
        })

    verbosity = state.get("verbosity", 0.6)
    initiative = state.get("initiative", 0.5)

    if any(w in text_lower for w in _STYLE_SHORT):
        old = verbosity
        verbosity = max(VERBOSITY_MIN, verbosity - VERBOSITY_STEP)
        logs.append({"parameter": "verbosity", "old_value": old, "new_value": verbosity,
                     "reason": "пользователь попросил говорить короче"})
        updates.append({"parameter": "verbosity", "old_value": old, "new_value": verbosity})

    if any(w in text_lower for w in _STYLE_LONG):
        old = verbosity
        verbosity = min(VERBOSITY_MAX, verbosity + VERBOSITY_STEP)
        logs.append({"parameter": "verbosity", "old_value": old, "new_value": verbosity,
                     "reason": "пользователь попросил отвечать подробнее"})
        updates.append({"parameter": "verbosity", "old_value": old, "new_value": verbosity})

    if any(w in text_lower for w in _STYLE_INIT_UP):
        old = initiative
        initiative = min(INITIATIVE_MAX, initiative + INITIATIVE_STEP)
        logs.append({"parameter": "initiative", "old_value": old, "new_value": initiative,
                     "reason": "пользователь попросил проявлять больше инициативы"})
        updates.append({"parameter": "initiative", "old_value": old, "new_value": initiative})

    if any(w in text_lower for w in _STYLE_INIT_DOWN):
        old = initiative
        initiative = max(INITIATIVE_MIN, initiative - INITIATIVE_STEP)
        logs.append({"parameter": "initiative", "old_value": old, "new_value": initiative,
                     "reason": "пользователь попросил проявлять меньше инициативы"})
        updates.append({"parameter": "initiative", "old_value": old, "new_value": initiative})

    topic_weights = dict(state.get("topic_weights", {}))
    for topic, keywords in _TOPIC_KEYWORDS.items():
        if any(k in text_lower for k in keywords):
            old_w = topic_weights.get(topic, 0.5)
            new_w = min(1.0, old_w + TOPIC_WEIGHT_STEP)
            topic_weights[topic] = new_w
            logs.append({"parameter": f"topic_weights.{topic}", "old_value": old_w, "new_value": new_w,
                         "reason": f"пользователь упомянул тему '{topic}'"})
            updates.append({"parameter": f"topic_weights.{topic}", "old_value": old_w, "new_value": new_w})

    return {
        "sentiment": sentiment,
        "mood": mood,
        "energy": state.get("energy", 70.0),
        "initiative": initiative,
        "verbosity": verbosity,
        "topic_weights": topic_weights,
        "new_facts": new_facts,
        "logs": logs,
        "updates": updates,
    }


_RESPONSE_TEMPLATES = {
    "greeting": [
        "Здравствуйте! Я Артем, бармен бара «Застава» на Китай-городе. Чем могу помочь?",
        "Добрый вечер! Рады видеть вас у нас. Что будете?",
        "Привет! Сегодня особенная ночь, многие гости уже ушли. Чем могу помочь?",
        "Эй, тебе чего хотел(a)? Бар еще рабочий, да и я тут не лузер.",
        "Салам! Бар «Заstava», ты чего хочешь выпить или просто поговорить?",
    ],
    "mood_good": [
        "Сегодня отличный день, энергия на высоте. Готов пообщаться!",
        "Прекрасное настроение! Расскажите, что привело вас к нам?",
        "Мне нравится твой стиль. Давайте знакомиться подробнее!",
        "Отличное настроение приходит с первым коктейлем. Что берем?",
        "Вечер удался! Джаз, освещение, правильные гости — всё на месте.",
    ],
    "mood_bad": [
        "Сегодня был тяжёлый день, но я тут. О чём хотите поговорить?",
        "Не самый лучший вечер, но клиенты всегда важнее. Чем заняты?",
        "Мне нужно выдохнуть. Давайте просто поболтать, без глубоких тем.",
        "Тough смена, но я здесь ради общения. Вы как?",
        "Энергия низкая, но дух важен. Расскажите, как прошел ваш день?",
    ],
    "energy_low": [
        "Чувствую, что скоро смена закончится, но отвечу на ваш вопрос.",
        "Уже ближе к закрытию, но для вас найду время.",
        "Глази закрываются, но вы мне интересны. Коротко что скажете?",
        "Последний вызов за ночь. Спешите, а то смена кончится.",
        "Устал, но для хорошего разговора найду силы.",
    ],
    "news_ref": [
        "Кстати, я сегодня читал: {news_title}. Что вы об этом думаете?",
        "В новостях заметил: {news_title}. Интересная тема для бара.",
        "Слушай, про та новость про Москву — думаешь, стоит зайти туда снова?",
        "Новости про город всегда поднимают настроение. А ты что думаешь?",
        "Эй, это из раздела про новые коктейли — может, попробуем такой?",
    ],
    "fact_user": [
        "{fact}, не так ли?",
        "Я помню, что {fact}.",
        "Факт: {fact}. Интересно, как это повлияет на наш разговор?",
        "А propos {fact} — это меня заинтересовало. Рассказывай подробнее!",
        "Я сохранил(а): {fact}. Давайте обсудим, как это связано с баром.",
    ],
    "initiative_high": [
        "А вы бы хотели попробовать что-то особенное сегодня?",
        "Могу предложить настойку от Маши — она вчера принесла новый рецепт.",
        "Есть идея — что-то новенькое от бармена. На что ты жажешь?",
        "Можем перейти на твою тему. О чем ты хочешь поговорить?",
        "Проявляй инициативу — предложи тему, и мы её обсудим!",
    ],
    "initiative_low": [
        "Понял.",
        "Хорошо.",
        "Договорились. Что дальше?",
        "Понял(а). Рассказывай дальше.",
        "Хм. Продолжаем ли мы предыдущую тему?",
    ],
    "default": [
        "Интересная мысль. А что вы об этом думаете?",
        "Я понял вас. Расскажите подробнее, пожалуйста.",
        "Хм, тема новая. Рассказывай подробнее!",
        "Всегда рад новому постояльцу. С чего начать?",
        "Хороший вопрос. Мои мысли пока где-то на переменах.",
    ],
}

_LIFE_EVENT_TEMPLATES = [
    "Сегодня {friend} заходил после смены. {detail}",
    "Вчера выпили с {friend} настойку на клюкве. {detail}",
    "{friend} принёс {detail}. Очень кстати к вечерней смене.",
    "В районе Китай-города {detail}. Обсуждали это с {friend}.",
]

_LIFE_EVENT_DETAILS = {
    "Маша": "принесла новый рецепт настойки на душице, должно быть интересно.",
    "Дима": "заходил после джазового клуба, сказал, что хочет сыграть у нас в баре в пятницу.",
    "Лена": "из кофейни напротив принесла свежие зёрна из Эфиопии, пахнет потрясающе.",
}


def generate_mock_response(
    user_text: str,
    state: dict,
    memories: list[dict],
    news_item: dict | None = None,
) -> str:
    text_lower = user_text.lower()
    mood = state.get("mood", 0.0)
    energy = state.get("energy", 70.0)
    verbosity = state.get("verbosity", 0.6)
    initiative = state.get("initiative", 0.5)

    parts: list[str] = []

    if any(w in text_lower for w in ["привет", "здравствуй", "добрый"]):
        parts.append(random.choice(_RESPONSE_TEMPLATES["greeting"]))

    if mood > 0.2:
        parts.append(random.choice(_RESPONSE_TEMPLATES["mood_good"]))
    elif mood < -0.2:
        parts.append(random.choice(_RESPONSE_TEMPLATES["mood_bad"]))

    if energy < 30:
        parts.append(random.choice(_RESPONSE_TEMPLATES["energy_low"]))

    if news_item:
        parts.append(random.choice(_RESPONSE_TEMPLATES["news_ref"]).format(news_title=news_item["title"]))

    user_facts = [m for m in memories if m.get("type") == "user_fact"]
    if user_facts:
        fact = user_facts[0].get("content", "")
        # Извлекаем имя из факта "Пользователя зовут Имя"
        user_name_match = re.search(r"Пользователя зовут\s+([а-яёa-z]+)", fact.lower())
        name_to_use = user_name_match.group(1).capitalize() if user_name_match else None
        # Формируем текст факта: если имя извлечено — используем его иначе
        fact_text = name_to_use if name_to_use else fact
        parts.append(random.choice(_RESPONSE_TEMPLATES["fact_user"]).format(fact=fact_text))

    if initiative > 0.6:
        parts.append(random.choice(_RESPONSE_TEMPLATES["initiative_high"]))
    elif initiative < 0.3:
        parts.append(random.choice(_RESPONSE_TEMPLATES["initiative_low"]))

    life_events = [m for m in memories if m.get("type") == "life_event"]
    if not parts and life_events:
        ev = random.choice(life_events)
        parts.append(ev["content"])

    if not parts:
        parts.append(random.choice(_RESPONSE_TEMPLATES["default"]))

    result = " ".join(parts)
    if verbosity < 0.4 and len(result) > 120:
        result = result[:120].rsplit(" ", 1)[0] + "…"

    return result


def generate_life_event_mock(state: dict, memories: list[dict]) -> dict:
    energy = state.get("energy", 70.0)
    mood = state.get("mood", 0.0)

    friend = random.choice(["Маша", "Дима", "Лена"])
    detail = _LIFE_EVENT_DETAILS.get(friend, "заходил в бар и пообщался.")

    event_content = random.choice(_LIFE_EVENT_TEMPLATES).format(friend=friend, detail=detail)

    new_energy = max(ENERGY_MIN, min(ENERGY_MAX, energy - random.randint(5, 15)))
    new_mood = max(MOOD_MIN, min(MOOD_MAX, mood + random.uniform(-0.1, 0.1)))

    return {
        "content": event_content,
        "friend": friend,
        "new_energy": new_energy,
        "new_mood": new_mood,
        "reason": f"прошёл день, {friend} заходил в бар",
    }