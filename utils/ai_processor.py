"""Отправка диалога в LLM и проверка структурированного JSON-ответа."""

from __future__ import annotations

import copy
import json
import logging
import os
import re
from typing import Any, TypedDict, cast

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError

from .errors import AIProcessingError

load_dotenv()
logger = logging.getLogger(__name__)


class ReportData(TypedDict):
    """Контракт структурированных данных, передаваемых между этапами."""

    client_name: str
    topic: str
    main_request: str
    mood: str
    next_steps: list[str]
    deadline: str
    budget: str
    wishes: list[str]
    image_prompt: str


STRING_FIELDS = (
    "client_name",
    "topic",
    "main_request",
    "mood",
    "deadline",
    "budget",
    "image_prompt",
)
LIST_FIELDS = ("next_steps", "wishes")

SYSTEM_PROMPT = """
Ты преобразуешь расшифровку делового диалога в данные для отчёта на русском языке.
Верни только один валидный JSON-объект без Markdown и пояснений. Не выдумывай факты:
если сведений нет, используй строку «Не указано» или пустой массив.

Обязательная структура:
{
  "client_name": "имя человека или компании",
  "topic": "краткая тема обращения",
  "main_request": "основной запрос одним связным абзацем",
  "mood": "настроение клиента по диалогу",
  "next_steps": ["конкретный следующий шаг"],
  "deadline": "желаемые сроки",
  "budget": "бюджет или «Не указано»",
  "wishes": ["важное пожелание клиента"],
  "image_prompt": "детальный промпт на русском языке для иллюстрации к отчёту: предмет, стиль, композиция, свет и цвета; без текста, логотипов и водяных знаков"
}
""".strip()

_DEMO_REPORT: ReportData = {
    "client_name": "Кофейня «Северный свет»",
    "topic": "Дизайн и разработка лендинга для спешелти-кофейни",
    "main_request": (
        "Клиенту нужен адаптивный одностраничный сайт с меню и ценами, историей команды, "
        "фотографиями интерьера, картой и формой предзаказа. Перед вёрсткой необходимо "
        "подготовить прототип и две визуальные концепции."
    ),
    "mood": "Заинтересованность и конструктивный настрой",
    "next_steps": [
        "Подготовить прототип лендинга и две визуальные концепции.",
        "Согласовать выбранное направление с клиентом.",
        "После согласования приступить к адаптивной вёрстке.",
    ],
    "deadline": "Первая версия — до 25 декабря 2026 г.",
    "budget": "До 120 000 ₽",
    "wishes": [
        "Тёплая минималистичная стилистика без стокового вида.",
        "Тёмно-синий и коралловый цвета.",
        "Меню, история команды, интерьер, карта и форма предзаказа.",
    ],
    "image_prompt": (
        "Широкая editorial-иллюстрация современного дизайна сайта кофейни: объёмный "
        "интерфейс браузера над рабочим столом дизайнера, прозрачные панели и сетка "
        "прототипа, тёмно-синий и коралловый цвета, мягкий студийный свет, современный "
        "сдержанный 3D-стиль, без людей, текста, логотипов и водяных знаков."
    ),
}


def get_demo_report(report_type: str = "client") -> ReportData:
    """Возвращает воспроизводимые данные для локальной демонстрации без API."""
    if report_type not in {"client", "design"}:
        raise AIProcessingError(f"Неизвестный тип отчёта: {report_type}")
    logger.info("Используются демонстрационные структурированные данные (без API)")
    return copy.deepcopy(_DEMO_REPORT)


def extract_json(content: str) -> dict[str, Any]:
    """Извлекает JSON даже из Markdown-обёртки или текста вокруг объекта."""
    if not content or not content.strip():
        raise AIProcessingError("Модель вернула пустой ответ")

    cleaned = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", content.strip(), flags=re.I)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        if start < 0:
            raise AIProcessingError("В ответе модели не найден JSON-объект") from None
        try:
            parsed, _ = json.JSONDecoder().raw_decode(cleaned[start:])
        except json.JSONDecodeError as exc:
            raise AIProcessingError(f"Некорректный JSON в ответе модели: {exc.msg}") from exc

    if not isinstance(parsed, dict):
        raise AIProcessingError("Ожидался JSON-объект, а не массив или скалярное значение")
    return parsed


def validate_report_data(data: dict[str, Any]) -> ReportData:
    """Проверяет контракт данных и возвращает нормализованную копию."""
    if not isinstance(data, dict):
        raise AIProcessingError("Данные отчёта должны быть JSON-объектом")

    normalized: dict[str, Any] = {}
    missing = [field for field in (*STRING_FIELDS, *LIST_FIELDS) if field not in data]
    if missing:
        raise AIProcessingError("В JSON отсутствуют поля: " + ", ".join(missing))

    for field in STRING_FIELDS:
        value = data[field]
        if not isinstance(value, str):
            raise AIProcessingError(f"Поле {field} должно быть строкой")
        normalized[field] = value.strip() or "Не указано"

    for field in LIST_FIELDS:
        value = data[field]
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            raise AIProcessingError(f"Поле {field} должно быть массивом строк")
        normalized[field] = [item.strip() for item in value if item.strip()]

    if not normalized["next_steps"]:
        normalized["next_steps"] = ["Уточнить следующие шаги с клиентом."]
    return cast(ReportData, normalized)


def process_dialog_with_ai(
    text: str,
    *,
    client: Any | None = None,
    model: str | None = None,
) -> ReportData:
    """Передаёт диалог в OpenAI-совместимую LLM и возвращает проверенный JSON."""
    if not text or not text.strip():
        raise AIProcessingError("Текст диалога пуст")

    if client is None:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise AIProcessingError(
                "Не задан OPENAI_API_KEY. Создайте .env по образцу .env.example "
                "или запустите с флагом --demo."
            )
        client_kwargs: dict[str, Any] = {
            "api_key": api_key,
            "timeout": 60.0,
            "max_retries": 2,
        }
        base_url = os.getenv("OPENAI_BASE_URL", "").strip()
        if base_url:
            client_kwargs["base_url"] = base_url
        client = OpenAI(**client_kwargs)

    model_name = model or os.getenv("OPENAI_TEXT_MODEL", "gpt-4o-mini")
    logger.info("Отправка диалога в LLM: модель=%s, символов=%d", model_name, len(text))
    try:
        response = client.chat.completions.create(
            model=model_name,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text.strip()},
            ],
        )
    except OpenAIError as exc:
        logger.exception("Ошибка API при анализе диалога")
        raise AIProcessingError(f"LLM не смогла обработать диалог: {exc}") from exc

    try:
        content = response.choices[0].message.content
    except (AttributeError, IndexError, TypeError) as exc:
        raise AIProcessingError("API вернул ответ неожиданной структуры") from exc

    data = validate_report_data(extract_json(content or ""))
    logger.info(
        "JSON получен и проверен: полей=%d, следующих шагов=%d",
        len(data),
        len(data["next_steps"]),
    )
    return data
