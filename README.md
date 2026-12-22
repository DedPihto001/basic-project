# AI Client Report Generator

Учебный проект по конспекту «AI-автоматизация»: приложение принимает расшифровку диалога, получает от LLM структурированный JSON, подставляет данные в HTML через Jinja2 и сохраняет PDF через WeasyPrint. Дизайн-отчёт дополнительно содержит изображение, сгенерированное ИИ.

## Возможности

- чтение диалога из UTF-8 файла;
- отправка текста в OpenAI-совместимую LLM и получение JSON;
- проверка обязательных полей и типов данных;
- извлечение JSON даже из Markdown-обёртки;
- два типа отчёта: `client` и `design`;
- генерация изображения через Images API, поддержка base64 и URL;
- локальная вставка изображения в PDF через абсолютный `file://` URI;
- логирование в консоль и `logs/app.log`;
- понятные ошибки с ненулевым кодом завершения;
- демонстрационный режим без API-ключа и автотесты.

## Структура

```text
basic-project/
├── assets/
│   └── ai_design_concept.png     # ИИ-иллюстрация для демо
├── examples/
│   ├── client_dialog.txt
│   └── design_dialog.txt
├── logs/
│   └── app.log                   # Создаётся при запуске
├── reports/
│   └── example_report.pdf        # Готовый пример после генерации
├── templates/
│   └── report_template.html
├── tests/
│   ├── test_ai_processor.py
│   ├── test_image_generator.py
│   └── test_pdf_generator.py
├── utils/
│   ├── ai_processor.py           # LLM, JSON, валидация
│   ├── errors.py
│   ├── image_generator.py        # Images API и PNG
│   └── pdf_generator.py          # Jinja2 и WeasyPrint
├── .env.example
├── .gitignore
├── main.py
├── requirements.txt
└── README.md
```

## Установка

Требуется Python 3.10+.

```bash
python -m venv .venv
```

Windows (PowerShell):

```powershell
.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
source .venv/bin/activate
```

Затем:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

WeasyPrint использует системные библиотеки Pango/Cairo. Если импорт WeasyPrint завершается ошибкой библиотеки, установите их по официальной инструкции для своей ОС: <https://doc.courtbouillon.org/weasyprint/stable/first_steps.html>.

Для Windows официально рекомендуется MSYS2: в shell **UCRT64** выполните `pacman -S mingw-w64-ucrt-x86_64-pango`. Если MSYS2 установлен не в `C:\msys64`, добавьте в `.env` свой путь:

```env
WEASYPRINT_DLL_DIRECTORIES=C:\msys64\ucrt64\bin
```

## Быстрый запуск без API-ключа

Демонстрационный режим использует подготовленный JSON и заранее сгенерированную ИИ-иллюстрацию. Сетевые запросы и списание средств отсутствуют.

Из корня проекта:

```bash
python main.py examples/design_dialog.txt --report-type design --demo --output reports/example_report.pdf --keep-html
```

Базовый клиентский отчёт:

```bash
python main.py examples/client_dialog.txt --report-type client --demo
```

По умолчанию файл получает имя `reports/report_ГГГГ-ММ-ДД_ЧЧ-ММ-СС.pdf`.

## Запуск с реальным ИИ

1. Скопируйте `.env.example` в `.env`.
2. Укажите `OPENAI_API_KEY`.
3. При необходимости измените модели и размер изображения.

```env
OPENAI_API_KEY=ваш_ключ_ProxyAPI
OPENAI_BASE_URL=https://api.proxyapi.ru/v1
OPENAI_TEXT_MODEL=openai/gpt-4o-mini
OPENAI_IMAGE_MODEL=openai/gpt-image-1
OPENAI_IMAGE_SIZE=1536x1024
OPENAI_IMAGE_QUALITY=medium
```

Пример использует единый API ProxyAPI. Прежний адрес `https://api.proxyapi.ru/openai/v1` и другие старые варианты не применяются. Ключ остаётся прежним, пути `/chat/completions` и `/images/generations` клиент формирует автоматически. Полные идентификаторы с префиксом `openai/` соответствуют рекомендациям ProxyAPI. Инструкция по миграции: <https://proxyapi.ru/docs/migration>.

Для прямого обращения к OpenAI оставьте `OPENAI_BASE_URL` пустым и используйте идентификаторы без префикса: `gpt-4o-mini` и `gpt-image-1`.

Клиентский отчёт без изображения:

```bash
python main.py examples/client_dialog.txt --report-type client
```

Дизайн-отчёт с генерацией изображения:

```bash
python main.py examples/design_dialog.txt --report-type design
```

Названия моделей, поддерживаемые размеры и параметр `quality` должны соответствовать возможностям выбранного API. Генерация текста и особенно изображений может быть платной.

Готовое изображение можно передать явно, тогда Images API не вызывается:

```bash
python main.py examples/design_dialog.txt --report-type design --image assets/ai_design_concept.png
```

## Получаемый JSON

```json
{
  "client_name": "Кофейня «Северный свет»",
  "topic": "Дизайн и разработка лендинга",
  "main_request": "Основной запрос клиента",
  "mood": "Заинтересованность",
  "next_steps": ["Подготовить прототип"],
  "deadline": "До 25 декабря 2026 г.",
  "budget": "До 120 000 ₽",
  "wishes": ["Тёплая минималистичная стилистика"],
  "image_prompt": "Промпт для иллюстрации"
}
```

`validate_report_data()` отклоняет неполный или неправильно типизированный ответ, поэтому в шаблон не попадают непредсказуемые данные. Jinja2 автоматически экранирует текст.

## Тесты и проверка ошибок

```bash
python -m unittest discover -s tests -v
```

Проверяются разбор JSON, валидация, mocked-ответы LLM и Images API (base64 и URL), экранирование HTML, обработка отсутствующего изображения и реальное создание PDF через WeasyPrint. Тесты не выполняют сетевых запросов: ответы OpenAI и скачивание изображения замокированы.

В `.gitignore` исключены `.env`, рабочие логи и новые сгенерированные отчёты. В репозитории сохраняются только `.gitkeep` и демонстрационные `example_report.pdf` / `example_report.html`. Для данных отчёта объявлен `ReportData` (`TypedDict`), а `run()` аннотирован как `run(args: argparse.Namespace) -> Path`.

Пример проверки обработки ошибки:

```bash
python main.py missing.txt --demo
```

Команда завершится с кодом `1`, а причина появится в консоли и `logs/app.log`. Для подробной диагностики добавьте `--log-level DEBUG`.

## Примечание к демонстрационному результату

Файл `reports/example_report.pdf` создаётся локально в `--demo`: текстовый JSON в этом режиме не запрашивается у внешней LLM. Иллюстрация `assets/ai_design_concept.png` действительно сгенерирована ИИ заранее и включена в проект, чтобы итоговый PDF был воспроизводим без ключа. Режим без `--demo` выполняет полный сетевой пайплайн с LLM и Images API.
