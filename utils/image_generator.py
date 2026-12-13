"""Генерация изображения через OpenAI Images API и сохранение в PNG."""

from __future__ import annotations

import base64
import logging
import os
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4

import requests
from dotenv import load_dotenv
from openai import OpenAI, OpenAIError
from PIL import Image, UnidentifiedImageError

from .errors import ImageGenerationError

load_dotenv()
logger = logging.getLogger(__name__)


def generate_image(
    prompt: str,
    output_dir: str | Path = "assets",
    *,
    client: Any | None = None,
    model: str | None = None,
    size: str | None = None,
) -> Path:
    """Генерирует изображение, поддерживая base64- и URL-ответы API."""
    if not prompt or not prompt.strip():
        raise ImageGenerationError("Промпт для изображения пуст")

    if client is None:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise ImageGenerationError(
                "Для генерации изображения нужен OPENAI_API_KEY; "
                "в демонстрационном режиме используется готовая ИИ-иллюстрация."
            )
        client_kwargs: dict[str, Any] = {
            "api_key": api_key,
            "timeout": 120.0,
            "max_retries": 2,
        }
        base_url = os.getenv("OPENAI_BASE_URL", "").strip()
        if base_url:
            client_kwargs["base_url"] = base_url
        client = OpenAI(**client_kwargs)

    model_name = model or os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1")
    image_size = size or os.getenv("OPENAI_IMAGE_SIZE", "1536x1024")
    request: dict[str, Any] = {
        "model": model_name,
        "prompt": prompt.strip(),
        "size": image_size,
        "n": 1,
    }
    quality = os.getenv("OPENAI_IMAGE_QUALITY", "").strip()
    if quality:
        request["quality"] = quality

    logger.info("Генерация изображения: модель=%s, размер=%s", model_name, image_size)
    try:
        response = client.images.generate(**request)
        image_data = response.data[0]
    except OpenAIError as exc:
        logger.exception("Ошибка API при генерации изображения")
        raise ImageGenerationError(f"Не удалось сгенерировать изображение: {exc}") from exc
    except (AttributeError, IndexError, TypeError) as exc:
        raise ImageGenerationError("Images API вернул ответ неожиданной структуры") from exc

    try:
        if getattr(image_data, "b64_json", None):
            raw = base64.b64decode(image_data.b64_json, validate=True)
            logger.info("Изображение получено в формате base64")
        elif getattr(image_data, "url", None):
            logger.info("Скачивание изображения по временной ссылке")
            download = requests.get(image_data.url, timeout=(10, 60))
            download.raise_for_status()
            raw = download.content
        else:
            raise ImageGenerationError("API не вернул ни base64, ни URL изображения")

        with Image.open(BytesIO(raw)) as source:
            source.load()
            image = source if source.mode in {"RGB", "RGBA"} else source.convert("RGB")
            destination_dir = Path(output_dir)
            destination_dir.mkdir(parents=True, exist_ok=True)
            filename = f"ai_image_{datetime.now():%Y-%m-%d_%H-%M-%S}_{uuid4().hex[:6]}.png"
            output_path = destination_dir / filename
            image.save(output_path, format="PNG", optimize=True)
    except ImageGenerationError:
        raise
    except (ValueError, OSError, requests.RequestException, UnidentifiedImageError) as exc:
        logger.exception("Ошибка обработки или сохранения изображения")
        raise ImageGenerationError(f"Не удалось сохранить изображение: {exc}") from exc

    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise ImageGenerationError("Файл изображения не был создан")
    logger.info("Изображение сохранено: %s", output_path.resolve())
    return output_path.resolve()
