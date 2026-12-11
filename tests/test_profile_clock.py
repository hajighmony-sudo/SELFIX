"""Regression tests for Jalali/Gregorian live clock formatting."""
import unittest
from datetime import datetime, timezone

from services.profile import ProfileService


class ProfileClockTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 11, 13, 5, 6, tzinfo=timezone.utc)

    def test_time_uses_persian_digits(self):
        self.assertEqual(ProfileService.format_clock(self.now, "time"), "۱۳:۰۵")

    def test_seconds_are_included(self):
        self.assertEqual(ProfileService.format_clock(self.now, "seconds"), "۱۳:۰۵:۰۶")

    def test_gregorian_date(self):
        self.assertEqual(ProfileService.format_clock(self.now, "date"), "۲۰۲۶/۱۲/۱۱ ۱۳:۰۵")

    def test_jalali_date(self):
        result = ProfileService.format_clock(self.now, "jalali")
        self.assertTrue(result.startswith("۱۴۰۵/"))
        self.assertIn("۱۳:۰۵", result)


if __name__ == "__main__":
    unittest.main()
