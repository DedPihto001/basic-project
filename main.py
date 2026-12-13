"""Точка входа: python main.py examples/design_dialog.txt --report-type design --demo."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from dotenv import load_dotenv

from utils.ai_processor import get_demo_report, process_dialog_with_ai
from utils.errors import InputDataError, ReportPipelineError
from utils.image_generator import generate_image
from utils.pdf_generator import PROJECT_ROOT, generate_pdf

load_dotenv()
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Генератор PDF-отчёта: диалог → LLM → JSON → Jinja2 → WeasyPrint."
    )
    parser.add_argument("input", type=Path, help="UTF-8 текстовый файл с расшифровкой диалога")
    parser.add_argument(
        "--report-type",
        choices=("client", "design"),
        default="client",
        help="client — базовый отчёт; design — отчёт с ИИ-изображением",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Не обращаться к API: использовать пример JSON и готовую ИИ-иллюстрацию",
    )
    parser.add_argument("--image", type=Path, help="Использовать готовое изображение вместо генерации")
    parser.add_argument("--output", type=Path, help="Путь итогового PDF (по умолчанию reports/report_ДАТА.pdf)")
    parser.add_argument("--keep-html", action="store_true", help="Сохранить рядом заполненный HTML")
    parser.add_argument(
        "--log-level",
        choices=("DEBUG", "INFO", "WARNING", "ERROR"),
        default="INFO",
        help="Уровень логирования",
    )
    return parser.parse_args()


def configure_logging(level: str) -> None:
    log_dir = PROJECT_ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    file_handler = logging.FileHandler(log_dir / "app.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    logging.basicConfig(level=getattr(logging, level), handlers=[console, file_handler], force=True)


def run(args: argparse.Namespace) -> Path:
    logger.info("Этап 1/4: чтение входного файла")
    try:
        text = args.input.read_text(encoding="utf-8-sig").strip()
    except FileNotFoundError as exc:
        raise InputDataError(f"Входной файл не найден: {args.input}") from exc
    except UnicodeError as exc:
        raise InputDataError("Входной файл должен быть в кодировке UTF-8") from exc
    if not text:
        raise InputDataError("Входной файл не содержит текста диалога")
    logger.info("Диалог прочитан: %d символов", len(text))

    logger.info("Этап 2/4: получение структурированного JSON")
    data = get_demo_report(args.report_type) if args.demo else process_dialog_with_ai(text)

    logger.info("Этап 3/4: подготовка изображения")
    image_path = args.image
    if image_path is not None and not image_path.is_file():
        raise InputDataError(f"Изображение не найдено: {image_path}")

    if args.report_type == "design" and image_path is None:
        if args.demo:
            image_path = PROJECT_ROOT / "assets" / "ai_design_concept.png"
            if not image_path.is_file():
                raise InputDataError(f"Демонстрационная иллюстрация отсутствует: {image_path}")
            logger.info("Используется готовая ИИ-иллюстрация: %s", image_path)
        else:
            prompt = data["image_prompt"]
            if prompt == "Не указано":
                prompt = f"Современная абстрактная иллюстрация к теме: {data['topic']}, без текста"
            image_path = generate_image(prompt, PROJECT_ROOT / "assets")
    elif image_path is None:
        logger.info("Для выбранного типа отчёта изображение не требуется")

    logger.info("Этап 4/4: сборка HTML и PDF")
    output = generate_pdf(
        data,
        report_type=args.report_type,
        image_path=image_path,
        output_path=args.output,
        keep_html=args.keep_html,
    )
    return output


def main() -> int:
    args = parse_args()
    configure_logging(args.log_level)
    try:
        output = run(args)
    except ReportPipelineError as exc:
        logger.error("Генерация остановлена: %s", exc)
        return 1
    except PermissionError as exc:
        logger.error("Нет доступа к файлу или папке: %s", exc)
        return 1
    except Exception:
        logger.exception("Непредвиденная ошибка")
        return 1

    print(f"Отчёт успешно создан: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
