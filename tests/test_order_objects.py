from contextlib import closing
import importlib
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from models import Order
from order_repository import OrderRepository


class OrderObjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.database = Path(cls.directory.name) / 'orders.db'
        # Redirect app's existing startup initialisation to temporary data.
        connect = sqlite3.connect
        with patch('sqlite3.connect', side_effect=lambda *a, **k: connect(cls.database, **k)):
            cls.module = importlib.import_module('app')
        cls.original_database = cls.module.DATABASE
        cls.module.DATABASE = cls.database
        cls.client = cls.module.app.test_client()

    @classmethod
    def tearDownClass(cls):
        cls.module.DATABASE = cls.original_database
        cls.directory.cleanup()

    def test_records_become_distinct_objects_and_persist(self):
        repository = OrderRepository(self.database)
        first = repository.create('latte', 'Tina中文☕')
        second = repository.create('americano', 'Other')
        self.assertIsInstance(first, Order)
        self.assertNotEqual(first.order_id, second.order_id)
        restored = OrderRepository(self.database).get(first.order_id)
        self.assertIsNot(first, restored)
        self.assertEqual(restored.to_dict(), first.to_dict())
        self.assertTrue(restored.created_at)
        self.assertIsNone(repository.get(-1))

    def test_submit_preserves_response_and_saved_data(self):
        with patch.object(self.module, 'play_test_audio') as audio:
            response = self.client.post('/submit', data={'drink': 'latte', 'nickname': '  Tina☕  '})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json), {'order_id', 'drink', 'nickname', 'audio_started'})
        self.assertEqual(response.json['nickname'], 'Tina☕')
        self.assertTrue(response.json['audio_started'])
        self.assertEqual(OrderRepository(self.database).get(response.json['order_id']).nickname, 'Tina☕')
        audio.assert_called_once_with()

    def test_invalid_nicknames_do_not_save_or_play(self):
        for nickname in ['', '   ']:
            with closing(sqlite3.connect(self.database)) as c:
                before = c.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
            with patch.object(self.module, 'play_test_audio') as audio:
                response = self.client.post('/submit', data={'drink': 'latte', 'nickname': nickname})
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json, {'error': 'Nickname is required.'})
            audio.assert_not_called()
            with closing(sqlite3.connect(self.database)) as c:
                self.assertEqual(c.execute('SELECT COUNT(*) FROM orders').fetchone()[0], before)

    def test_audio_failure_still_returns_saved_order(self):
        with patch.object(self.module, 'play_test_audio', side_effect=FileNotFoundError('test audio')), patch.object(self.module.app.logger, 'exception'):
            response = self.client.post('/submit', data={'drink': 'latte', 'nickname': 'Tina'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json['audio_started'])
        self.assertIsNotNone(OrderRepository(self.database).get(response.json['order_id']))


if __name__ == '__main__':
    unittest.main()
