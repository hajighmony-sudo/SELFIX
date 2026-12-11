import unittest

from services.tools import _safe_calculate, current_weather_text, translate_text


class SafeCalculatorTests(unittest.TestCase):
    def test_basic_arithmetic(self):
        self.assertEqual(_safe_calculate("(12 + 8) * 3"), 60)
        self.assertEqual(_safe_calculate("7 // 2"), 3)
        self.assertAlmostEqual(_safe_calculate("2 ** 3"), 8)

    def test_rejects_python_calls_and_names(self):
        for expression in ("__import__('os')", "open('file')", "x + 1"):
            with self.subTest(expression=expression):
                with self.assertRaises(ValueError):
                    _safe_calculate(expression)

    def test_rejects_extreme_exponents(self):
        with self.assertRaises(ValueError):
            _safe_calculate("2 ** 13")


class OnlineToolValidationTests(unittest.IsolatedAsyncioTestCase):
    async def test_translation_rejects_empty_text_and_bad_language(self):
        with self.assertRaises(ValueError):
            await translate_text("", "en")
        with self.assertRaises(ValueError):
            await translate_text("hello", "english")

    async def test_weather_rejects_invalid_city_before_network(self):
        with self.assertRaises(ValueError):
            await current_weather_text("")
        with self.assertRaises(ValueError):
            await current_weather_text("x" * 81)


if __name__ == "__main__":
    unittest.main()
