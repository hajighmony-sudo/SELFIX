import unittest
from services.security import SecurityService
from database.models import Base, ContactLabel

class ContactLabelTests(unittest.TestCase):
    def test_aliases_normalize(self):
        self.assertEqual(SecurityService.normalize_contact_label('دوست'), 'friend')
        self.assertEqual(SecurityService.normalize_contact_label('enemy'), 'enemy')

    def test_invalid_label_is_rejected(self):
        with self.assertRaises(ValueError):
            SecurityService.normalize_contact_label('spy')

    def test_new_table_is_in_metadata(self):
        self.assertIn('contact_labels', Base.metadata.tables)
        self.assertEqual(ContactLabel.__tablename__, 'contact_labels')

if __name__ == '__main__':
    unittest.main()