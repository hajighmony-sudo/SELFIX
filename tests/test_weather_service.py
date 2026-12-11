import unittest

from services.tools import weather_description


class WeatherDescriptionTests(unittest.TestCase):
    def test_known_wmo_codes_are_localized(self):
        self.assertEqual(weather_description(0), "آسمان صاف")
        self.assertEqual(weather_description(61), "باران سبک")
        self.assertEqual(weather_description(95), "رعدوبرق")

    def test_unknown_or_invalid_codes_have_fallback(self):
        self.assertEqual(weather_description(999), "وضعیت نامشخص")
        self.assertEqual(weather_description(None), "وضعیت نامشخص")
        self.assertEqual(weather_description("invalid"), "وضعیت نامشخص")


if __name__ == "__main__":
    unittest.main()
