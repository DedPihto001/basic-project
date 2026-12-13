"""Подстановка JSON в Jinja2-шаблон и экспорт HTML в PDF через WeasyPrint."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .ai_processor import validate_report_data
from .errors import PDFGenerationError

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

jinja_env = Environment(
    loader=FileSystemLoader(PROJECT_ROOT / "templates"),
    autoescape=select_autoescape(("html", "xml")),
)


def render_report_html(
    data: dict[str, Any],
    *,
    report_type: str = "client",
    image_path: str | Path | None = None,
    generated_at: datetime | None = None,
) -> str:
    """Возвращает готовый HTML; изображение переводится в абсолютный file URI."""
    if report_type not in {"client", "design"}:
        raise PDFGenerationError(f"Неизвестный тип отчёта: {report_type}")

    report = validate_report_data(data)
    image_uri = None
    image_name = None
    if image_path is not None:
        path = Path(image_path).expanduser().resolve()
        if not path.is_file():
            raise PDFGenerationError(f"Файл изображения не найден: {path}")
        image_uri = path.as_uri()
        image_name = path.name

    moment = generated_at or datetime.now().astimezone()
    template = jinja_env.get_template("report_template.html")
    return template.render(
        report=report,
        report_type=report_type,
        report_title="Отчёт по диалогу с клиентом" if report_type == "client" else "Концепция дизайна по диалогу",
        generated_at=moment.strftime("%d.%m.%Y %H:%M"),
        image_uri=image_uri,
        image_name=image_name,
    )


def generate_pdf(
    data: dict[str, Any],
    *,
    report_type: str = "client",
    image_path: str | Path | None = None,
    output_path: str | Path | None = None,
    keep_html: bool = False,
) -> Path:
    """Создаёт PDF в reports/ либо по явно переданному пути."""
    logger.info("Подстановка данных в HTML-шаблон: тип=%s", report_type)
    html = render_report_html(data, report_type=report_type, image_path=image_path)

    if output_path is None:
        output = PROJECT_ROOT / "reports" / f"report_{datetime.now():%Y-%m-%d_%H-%M-%S}.pdf"
    else:
        output = Path(output_path).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    if keep_html:
        html_path = output.with_suffix(".html")
        html_path.write_text(html, encoding="utf-8")
        logger.info("Промежуточный HTML сохранён: %s", html_path)

    try:
        from weasyprint import HTML
    except (ImportError, OSError) as exc:
        raise PDFGenerationError(
            "WeasyPrint не запущен. Установите зависимости из requirements.txt; "
            "на Windows также может потребоваться системная библиотека Pango."
        ) from exc

    logger.info("Конвертация HTML в PDF через WeasyPrint")
    try:
        HTML(string=html, base_url=str(PROJECT_ROOT)).write_pdf(str(output))
    except Exception as exc:
        output.unlink(missing_ok=True)
        logger.exception("WeasyPrint не смог создать PDF")
        raise PDFGenerationError(f"Ошибка генерации PDF: {exc}") from exc

    if not output.is_file() or output.stat().st_size < 5:
        raise PDFGenerationError("PDF-файл отсутствует или пуст")
    with output.open("rb") as file:
        if file.read(4) != b"%PDF":
            output.unlink(missing_ok=True)
            raise PDFGenerationError("Созданный файл не является корректным PDF")

    logger.info("PDF успешно создан: %s (%d байт)", output, output.stat().st_size)
    return output
