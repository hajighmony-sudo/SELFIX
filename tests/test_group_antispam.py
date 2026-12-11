import unittest

from services.groups import GroupsService


class AntiSpamLimitTests(unittest.TestCase):
    def test_default_limits(self):
        self.assertEqual(GroupsService.normalize_anti_spam_limits(), (5, 6))

    def test_limits_are_clamped(self):
        self.assertEqual(GroupsService.normalize_anti_spam_limits(1, 0), (2, 2))
        self.assertEqual(GroupsService.normalize_anti_spam_limits(99, 999), (20, 60))

    def test_string_numbers_are_supported(self):
        self.assertEqual(GroupsService.normalize_anti_spam_limits("7", "12"), (7, 12))

    def test_invalid_values_are_rejected(self):
        with self.assertRaises(ValueError):
            GroupsService.normalize_anti_spam_limits("many", "seconds")


if __name__ == "__main__":
    unittest.main()
