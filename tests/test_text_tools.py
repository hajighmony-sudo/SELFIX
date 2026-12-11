import unittest

from services.text_tools import (
    decode_base64,
    encode_base64,
    pretty_json,
    sha256_text,
    text_statistics,
)


class TextToolsTests(unittest.TestCase):
    def test_base64_round_trip_unicode(self):
        source = "سلام SELFİX 🌦"
        self.assertEqual(decode_base64(encode_base64(source)), source)

    def test_base64_rejects_invalid_input(self):
        with self.assertRaises(ValueError):
            decode_base64("not base64!")

    def test_base64_rejects_non_utf8_payload(self):
        with self.assertRaises(ValueError):
            decode_base64(" /w== ")

    def test_sha256_is_stable(self):
        self.assertEqual(
            sha256_text("abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )

    def test_text_statistics(self):
        result = text_statistics("سلام دنیا\nSELFIX")
        self.assertEqual(result["words"], 3)
        self.assertEqual(result["lines"], 2)
        self.assertEqual(result["characters"], len("سلام دنیا\nSELFIX"))

    def test_json_pretty_prints_unicode(self):
        self.assertEqual(pretty_json('{"نام":"امین","ok":true}'), '{\n  "نام": "امین",\n  "ok": true\n}')

    def test_json_rejects_invalid_input(self):
        with self.assertRaises(ValueError):
            pretty_json("{invalid}")

    def test_rejects_empty_or_oversized_text(self):
        with self.assertRaises(ValueError):
            sha256_text("   ")
        with self.assertRaises(ValueError):
            text_statistics("x" * 6001)


if __name__ == "__main__":
    unittest.main()
