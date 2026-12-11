import unittest

from services.utility import parse_duration


class UtilityTests(unittest.TestCase):
    def test_parse_compound_duration(self):
        self.assertEqual(parse_duration("1d2h30m"), 95400)

    def test_parse_seconds(self):
        self.assertEqual(parse_duration("15s"), 15)

    def test_parse_persian_duration_units_and_digits(self):
        self.assertEqual(parse_duration("۳۰ثانیه"), 30)
        self.assertEqual(parse_duration("۲۵دقیقه"), 1500)
        self.assertEqual(parse_duration("۱ساعت۳۰دقیقه"), 5400)
        self.assertEqual(parse_duration("۲روز۳ساعت"), 183600)

    def test_rejects_malformed_duration(self):
        for value in ("", "10", "1mgarbage", "1h-2m"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_duration(value)

    def test_rejects_out_of_range_duration(self):
        for value in ("4s", "31d"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_duration(value)


if __name__ == "__main__":
    unittest.main()
