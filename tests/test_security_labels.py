import unittest

from services.security import SecurityService


class ContactLabelValidationTests(unittest.TestCase):
    def test_persian_and_english_labels_are_normalized(self):
        self.assertEqual(SecurityService.normalize_contact_label("دوست"), "friend")
        self.assertEqual(SecurityService.normalize_contact_label(" ENEMY "), "enemy")

    def test_unknown_label_is_rejected(self):
        with self.assertRaises(ValueError):
            SecurityService.normalize_contact_label("watch")


if __name__ == "__main__":
    unittest.main()
