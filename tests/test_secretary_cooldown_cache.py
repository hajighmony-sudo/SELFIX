import unittest

from services.messaging import MessagingService


class SecretaryCooldownCacheTests(unittest.TestCase):
    def setUp(self):
        self.service = MessagingService(client=None)

    def test_expired_entries_are_removed(self):
        self.service._secretary_last_sent = {1: 10.0, 2: 95.0}
        self.service._prune_secretary_cooldowns(100.0, incoming_chat_id=3, max_age_seconds=60)
        self.assertNotIn(1, self.service._secretary_last_sent)
        self.assertIn(2, self.service._secretary_last_sent)

    def test_oldest_entry_is_evicted_before_adding_a_new_chat(self):
        self.service._secretary_last_sent = {1: 98.0, 2: 99.0, 3: 99.5}
        self.service._prune_secretary_cooldowns(
            100.0, incoming_chat_id=4, max_entries=3, max_age_seconds=1000
        )
        self.assertNotIn(1, self.service._secretary_last_sent)
        self.assertEqual(len(self.service._secretary_last_sent), 2)

    def test_existing_chat_is_not_evicted_at_capacity(self):
        self.service._secretary_last_sent = {1: 98.0, 2: 99.0}
        self.service._prune_secretary_cooldowns(
            100.0, incoming_chat_id=1, max_entries=2, max_age_seconds=1000
        )
        self.assertEqual(self.service._secretary_last_sent, {1: 98.0, 2: 99.0})


if __name__ == "__main__":
    unittest.main()
