from __future__ import annotations

import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from utils.ai_processor import (
    extract_json,
    get_demo_report,
    process_dialog_with_ai,
    validate_report_data,
)
from utils.errors import AIProcessingError


class FakeCompletions:
    def __init__(self, payload: dict):
        self.payload = payload
        self.last_request = None

    def create(self, **kwargs):
        self.last_request = kwargs
        message = SimpleNamespace(content=json.dumps(self.payload, ensure_ascii=False))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class AIProcessorTests(unittest.TestCase):
    def test_extract_json_from_markdown_fence(self):
        data = get_demo_report()
        parsed = extract_json("```json\n" + json.dumps(data, ensure_ascii=False) + "\n```")
        self.assertEqual(parsed["client_name"], data["client_name"])

    def test_extract_json_with_surrounding_text(self):
        data = get_demo_report()
        parsed = extract_json("Ответ:\n" + json.dumps(data, ensure_ascii=False) + "\nГотово")
        self.assertEqual(parsed["topic"], data["topic"])

    def test_validation_rejects_missing_field(self):
        data = get_demo_report()
        del data["budget"]
        with self.assertRaisesRegex(AIProcessingError, "budget"):
            validate_report_data(data)

    def test_mocked_openai_response(self):
        completions = FakeCompletions(get_demo_report("design"))
        client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
        result = process_dialog_with_ai("Клиент: нужен сайт", client=client, model="test-model")
        self.assertEqual(result["budget"], "До 120 000 ₽")
        self.assertEqual(completions.last_request["response_format"], {"type": "json_object"})
        self.assertEqual(completions.last_request["model"], "test-model")

    def test_missing_api_key_has_actionable_error(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            with self.assertRaisesRegex(AIProcessingError, "--demo"):
                process_dialog_with_ai("Клиент: нужен сайт")

    def test_empty_dialog_is_rejected(self):
        with self.assertRaises(AIProcessingError):
            process_dialog_with_ai("   ")


if __name__ == "__main__":
    unittest.main()
