"""Понятные ошибки прикладного уровня для всего пайплайна."""


class ReportPipelineError(Exception):
    """Базовый класс ожидаемых ошибок приложения."""


class InputDataError(ReportPipelineError):
    """Входной файл отсутствует, пуст или имеет неверный формат."""


class AIProcessingError(ReportPipelineError):
    """Не удалось получить или разобрать структурированный ответ LLM."""


class ImageGenerationError(ReportPipelineError):
    """Не удалось сгенерировать, скачать или сохранить изображение."""


class PDFGenerationError(ReportPipelineError):
    """Не удалось собрать HTML или сохранить PDF."""
