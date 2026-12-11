"""Unit tests for the safe arithmetic evaluator."""
import unittest

from services.tools import _safe_calculate


class SafeCalculatorTests(unittest.TestCase):
    def test_operator_precedence(self):
        self.assertEqual(_safe_calculate("2 + 3 * 4"), 14)

    def test_parentheses_and_unary(self):
        self.assertEqual(_safe_calculate("-(2 + 3) * 2"), -10)

    def test_division(self):
        self.assertEqual(_safe_calculate("7 / 2"), 3.5)

    def test_rejects_names_and_calls(self):
        with self.assertRaises(ValueError):
            _safe_calculate("__import__('os').system('echo unsafe')")

    def test_rejects_boolean_values(self):
        with self.assertRaises(ValueError):
            _safe_calculate("True + 1")

    def test_limits_exponent(self):
        with self.assertRaises(ValueError):
            _safe_calculate("2 ** 13")

    def test_division_by_zero(self):
        with self.assertRaises(ZeroDivisionError):
            _safe_calculate("1 / 0")


if __name__ == "__main__":
    unittest.main()
