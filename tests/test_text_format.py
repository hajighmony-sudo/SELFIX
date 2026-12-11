import unittest

from services.messaging import MessagingService


class TextFormatTests(unittest.TestCase):
    def setUp(self):
        self.service = object.__new__(MessagingService)

    def test_supported_formats_wrap_escaped_text(self):
        cases = {
            "bold": ("<b>", "</b>"),
            "italic": ("<i>", "</i>"),
            "underline": ("<u>", "</u>"),
            "strike": ("<s>", "</s>"),
            "code": ("<code>", "</code>"),
            "spoiler": ("<tg-spoiler>", "</tg-spoiler>"),
        }
        for fmt, (opening, closing) in cases.items():
            with self.subTest(fmt=fmt):
                self.assertEqual(
                    self.service.apply_format("A < B & C", fmt),
                    opening + "A &lt; B &amp; C" + closing,
                )

    def test_normal_format_returns_escaped_plain_text(self):
        self.assertEqual(
            self.service.apply_format("A < B & C", "normal"),
            "A &lt; B &amp; C",
        )

    def test_unknown_format_does_not_add_markup(self):
        self.assertEqual(self.service.apply_format("hello", "unknown"), "hello")


if __name__ == "__main__":
    unittest.main()
