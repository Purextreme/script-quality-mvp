import unittest

from src.utils_json import parse_json_with_fallback


class JsonExtractTests(unittest.TestCase):
    def test_pure_json(self):
        result = parse_json_with_fallback('{"status": "ok"}')
        self.assertTrue(result.success)
        self.assertEqual(result.data["status"], "ok")

    def test_json_with_explanation_text(self):
        result = parse_json_with_fallback('下面是结果：{"status": "ok", "value": 1}谢谢')
        self.assertTrue(result.success)
        self.assertEqual(result.data["value"], 1)

    def test_json_in_markdown_code_block(self):
        result = parse_json_with_fallback('```json\n{"status": "ok"}\n```')
        self.assertTrue(result.success)
        self.assertEqual(result.data["status"], "ok")

    def test_invalid_json(self):
        result = parse_json_with_fallback("not json")
        self.assertFalse(result.success)
        self.assertIn("JSON parse error", result.error)


if __name__ == "__main__":
    unittest.main()
