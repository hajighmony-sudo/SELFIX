import re
import unittest

from selfbot.client import FORCE_JOIN_COMMAND_PATTERN, REPORT_COMMAND_PATTERN


class CommandPatternTests(unittest.TestCase):
    def test_force_join_accepts_persian_and_english_commands(self):
        pattern = re.compile(FORCE_JOIN_COMMAND_PATTERN, re.I)
        for command in (".عضویت اجباری روشن @channel_name", "عضویت اجباری خاموش",
                        ".forcejoin on channel_name", "forcejoin off"):
            with self.subTest(command=command):
                self.assertIsNotNone(pattern.fullmatch(command))

    def test_report_accepts_only_the_report_command(self):
        pattern = re.compile(REPORT_COMMAND_PATTERN, re.I)
        self.assertIsNotNone(pattern.fullmatch(".گزارش"))
        self.assertIsNotNone(pattern.fullmatch("گزارش"))
        self.assertIsNone(pattern.fullmatch(".گزارش اضافه"))


if __name__ == "__main__":
    unittest.main()
