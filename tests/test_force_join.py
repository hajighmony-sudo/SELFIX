import unittest

from services.groups import GroupsService


class ForceJoinChannelTests(unittest.TestCase):
    def test_normalizes_public_channel_username(self):
        self.assertEqual(GroupsService.normalize_force_join_channel("@example_channel"), "example_channel")
        self.assertEqual(GroupsService.normalize_force_join_channel("https://t.me/example_channel"), "example_channel")

    def test_rejects_invalid_channel_values(self):
        for value in ("", "https://example.com/channel", "a", "bad name", "https://t.me/"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    GroupsService.normalize_force_join_channel(value)


if __name__ == "__main__":
    unittest.main()
