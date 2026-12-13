from __future__ import annotations

import base64
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from utils.errors import ImageGenerationError
from utils.image_generator import generate_image


def png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (8, 6), color=(20, 35, 60)).save(buffer, format="PNG")
    return buffer.getvalue()


class FakeImages:
    def __init__(self, response):
        self.response = response
        self.last_request = None

    def generate(self, **kwargs):
        self.last_request = kwargs
        return self.response


class FakeDownload:
    def __init__(self, content: bytes):
        self.content = content

    def raise_for_status(self):
        return None


class ImageGeneratorTests(unittest.TestCase):
    def test_mocked_base64_response_is_saved_as_png(self):
        encoded = base64.b64encode(png_bytes()).decode("ascii")
        images = FakeImages(
            SimpleNamespace(data=[SimpleNamespace(b64_json=encoded, url=None)])
        )
        client = SimpleNamespace(images=images)

        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            result = generate_image(
                "Тестовая иллюстрация",
                directory,
                client=client,
                model="mock-image-model",
                size="1024x1024",
            )
            with Image.open(result) as image:
                self.assertEqual(image.size, (8, 6))
                self.assertEqual(image.format, "PNG")

        self.assertEqual(images.last_request["model"], "mock-image-model")
        self.assertEqual(images.last_request["n"], 1)

    @patch("utils.image_generator.requests.get")
    def test_mocked_url_response_uses_mocked_downloader(self, mocked_get):
        mocked_get.return_value = FakeDownload(png_bytes())
        images = FakeImages(
            SimpleNamespace(
                data=[SimpleNamespace(b64_json=None, url="https://example.test/image.png")]
            )
        )
        client = SimpleNamespace(images=images)

        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            result = generate_image("Тестовая иллюстрация", directory, client=client)
            self.assertTrue(result.is_file())

        mocked_get.assert_called_once_with(
            "https://example.test/image.png",
            timeout=(10, 60),
        )

    def test_empty_prompt_is_rejected_without_api_call(self):
        with self.assertRaises(ImageGenerationError):
            generate_image("   ", client=SimpleNamespace())


if __name__ == "__main__":
    unittest.main()
