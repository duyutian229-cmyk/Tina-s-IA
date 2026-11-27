from contextlib import closing
import importlib
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from database import connect, initialize_database
from models import Order
from order_repository import OrderRepository


class OrderObjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bootstrap = tempfile.TemporaryDirectory()
        # The import must never initialise the real application database in tests.
        with patch.dict(os.environ, {'CAFE_MUSIC_DATABASE': str(Path(cls.bootstrap.name) / 'bootstrap.db'), 'CAFE_MUSIC_PLAYBACK': '0'}):
            cls.module = importlib.import_module('app')
        cls.original_database = cls.module.DATABASE
        cls.original_audio_directory = cls.module.AUDIO_DIRECTORY

    @classmethod
    def tearDownClass(cls):
        cls.module.DATABASE = cls.original_database
        cls.module.AUDIO_DIRECTORY = cls.original_audio_directory
        cls.bootstrap.cleanup()

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.database = Path(self.directory.name) / 'orders.db'
        initialize_database(self.database)
        self.module.DATABASE = self.database
        self.audio = Path(self.directory.name) / "audio"
        self.audio.mkdir()
        self.module.AUDIO_DIRECTORY = self.audio
        self.client = self.module.app.test_client()
        self.client.environ_base['HTTP_X_STAFF_TOKEN'] = self.module._staff_token
        self.addCleanup(self.directory.cleanup)

    def test_records_become_distinct_objects_and_persist(self):
        repository = OrderRepository(self.database)
        first = repository.create('latte', 'Tina中文☕', 'calm')
        second = repository.create('americano', 'Other')
        self.assertIsInstance(first, Order)
        self.assertNotEqual(first.order_id, second.order_id)
        restored = OrderRepository(self.database).get(first.order_id)
        self.assertIsNot(first, restored)
        self.assertEqual(restored.to_dict(), first.to_dict())
        self.assertEqual(restored.ambience, 'calm')
        self.assertTrue(restored.created_at)
        self.assertIsNone(repository.get(-1))

    def test_home_renders_menu_and_ambience(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Caf', response.data)
        self.assertIn(b'No preference', response.data)
        self.assertIn(b'cold_brew', response.data)

    def test_submit_and_lookup_preserve_saved_data(self):
        with patch.object(self.module, 'play_test_audio') as audio:
            response = self.client.post('/submit', data={'drink': 'latte', 'nickname': '  Tina☕  ', 'ambience': 'warm'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['nickname'], 'Tina☕')
        self.assertEqual(response.json['ambience'], 'warm')
        self.assertFalse(response.json['audio_started'])
        audio.assert_not_called()
        with patch.object(self.module, 'play_test_audio') as audio:
            restored = self.client.get(f"/orders/{response.json['order_id']}")
        self.assertEqual(restored.status_code, 200)
        for key in ('order_id', 'drink', 'nickname', 'created_at', 'ambience', 'drink_id'):
            self.assertEqual(restored.json[key], response.json[key])
        audio.assert_not_called()

    def test_absent_context_and_long_nickname(self):
        nickname = '中文☕!' * 1000
        with patch.object(self.module, 'play_test_audio'):
            response = self.client.post('/submit', data={'drink': 'latte', 'nickname': nickname})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['nickname'], nickname)
        self.assertIsNone(response.json['ambience'])

    def test_invalid_inputs_do_not_save_or_play(self):
        for data in [{}, {'drink': 'latte', 'nickname': '   '},
                     {'drink': 'not-on-menu', 'nickname': 'Tina'},
                     {'nickname': 'Tina'},
                     {'drink': 'latte', 'nickname': 'Tina', 'ambience': 'invalid'}]:
            with self.subTest(data=data):
                with patch.object(self.module, 'play_test_audio') as audio:
                    response = self.client.post('/submit', data=data)
                self.assertEqual(response.status_code, 400)
                audio.assert_not_called()
        with closing(connect(self.database)) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM orders').fetchone()[0], 0)

    def test_missing_order_is_clear(self):
        response = self.client.get('/orders/99999')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json['error'], 'Order not found.')

    def test_manual_audio_failure_does_not_change_orders(self):
        response = self.client.post('/submit', data={'drink': 'latte', 'nickname': 'Tina'})
        with patch.object(self.module, 'play_test_audio', side_effect=FileNotFoundError('test audio')), patch.object(self.module.app.logger, 'exception'):
            audio = self.client.post('/test-audio')
        self.assertEqual(audio.status_code, 503)
        self.assertIsNotNone(OrderRepository(self.database).get(response.json['order_id']))

    def test_manual_audio_control(self):
        with patch.object(self.module, 'play_test_audio') as audio:
            response = self.client.post('/test-audio')
        self.assertEqual(response.status_code, 200)
        audio.assert_called_once_with()

    def test_queue_controls_pause_and_resume_worker(self):
        with patch.dict(self.module.app.config, {'PLAYBACK_ENABLED': True}), patch.object(self.module, 'ensure_worker') as worker, patch.object(self.module, 'play_test_audio') as play, patch.object(self.module, 'stop_test_audio') as stop:
            status = self.client.get('/status')
            self.assertEqual(status.status_code, 200)
            self.assertTrue(status.json['enabled'])
            self.assertIsNone(status.json['current_track'])
            self.assertEqual(self.client.post('/test-audio').status_code, 409)
            self.assertEqual(self.client.post('/stop-audio').status_code, 200)
            worker.return_value.set_paused.assert_called_with(True)
            self.assertEqual(self.client.post('/resume-audio').status_code, 200)
            worker.return_value.set_paused.assert_called_with(False)
            self.assertNotIn(b'<summary>Audio test controls</summary>', self.client.get('/').data)
            play.assert_not_called()
            stop.assert_not_called()

    def test_recommendation_is_saved_and_retrieved_without_rescoring(self):
        import json
        from music_library import import_manifest
        manifest = Path(self.directory.name) / 'tracks.json'
        for name in ['one.ogg', 'two.ogg']:
            (self.audio / name).write_bytes(b'metadata-test-only')
        manifest.write_text(json.dumps([
            {'title': 'Bright', 'file': 'one.ogg', 'approved': True, 'tags': {'calm': 0, 'warm': 1, 'bright': 1}},
            {'title': 'Calm', 'file': 'two.ogg', 'approved': True, 'tags': {'calm': 1, 'warm': 0, 'bright': 0}},
        ]))
        import_manifest(manifest, self.database, self.audio)
        response = self.client.post('/submit', data={'drink': 'latte', 'nickname': 'Tina'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['recommendation']['title'], 'Bright')
        order_id = response.json['order_id']
        with closing(connect(self.database)) as c, c:
            c.execute('UPDATE track_tag SET intensity = 0')
        restored = self.client.get(f'/orders/{order_id}')
        self.assertEqual(restored.json['recommendation'], response.json['recommendation'])
        with closing(connect(self.database)) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM music_request').fetchone()[0], 1)

    def test_no_available_track_still_saves_order(self):
        with closing(connect(self.database)) as c, c:
            c.execute("INSERT INTO track (title,file_path,is_approved) VALUES ('Missing', 'missing.ogg', 1)")
        response = self.client.post('/submit', data={'drink': 'latte', 'nickname': 'Tina'})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json['recommendation'])
        with closing(connect(self.database)) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM orders').fetchone()[0], 1)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM music_request').fetchone()[0], 0)

    def test_invalid_track_rolls_back_new_order(self):
        with self.assertRaises(ValueError):
            OrderRepository(self.database).create('latte', 'Tina', recommended_track_id=999)
        with closing(connect(self.database)) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM orders').fetchone()[0], 0)

    def test_staff_page_and_controls_are_local_and_token_protected(self):
        self.assertEqual(self.client.get('/staff').status_code, 200)
        self.assertNotIn(b'id="close-music"', self.client.get('/').data)
        self.assertIn(b'id="close-music"', self.client.get('/staff').data)
        self.assertEqual(self.client.get('/staff', base_url='http://other.example').status_code, 403)
        for path in ['/staff', '/staff/status']:
            self.assertEqual(self.client.get(path, environ_overrides={'REMOTE_ADDR':'192.168.1.8'}).status_code, 403)
        for path in ['/stop-audio', '/resume-audio', '/test-audio']:
            self.assertEqual(self.client.post(path, environ_overrides={'REMOTE_ADDR':'192.168.1.8'}, headers={'X-Forwarded-For':'127.0.0.1'}).status_code, 403)
            self.assertEqual(self.client.post(path, headers={'X-Staff-Token':''}).status_code, 403)
            self.assertEqual(self.client.post(path, headers={'Origin':'https://other.example'}).status_code, 403)

    def seed_track(self):
        (self.audio / 'one.mp3').write_bytes(b'test metadata only')
        with closing(connect(self.database)) as c, c:
            track = c.execute("INSERT INTO track(title,file_path,is_approved) VALUES ('Warm song','one.mp3',1)").lastrowid
            c.executemany('INSERT INTO track_tag VALUES (?,?,?)', [(track,'warm',.5),(track,'bright',1),(track,'calm',0)])
        return track

    def test_concurrent_retries_create_one_order_and_request(self):
        self.seed_track()
        payload = {'drink':'latte','nickname':'Tina','submission_key':str(uuid4())}
        def send(_):
            with self.module.app.test_client() as client:
                response = client.post('/submit', data=payload)
                return response.status_code, response.json
        with ThreadPoolExecutor(max_workers=5) as pool:
            replies = list(pool.map(send, range(5)))
        self.assertEqual([code for code, _ in replies], [200] * 5)
        self.assertEqual(len({data['order_id'] for _, data in replies}), 1)
        with closing(connect(self.database)) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM orders').fetchone()[0], 1)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM music_request').fetchone()[0], 1)

    def test_key_conflict_and_new_intentional_order(self):
        key = str(uuid4())
        payload = {'drink':'latte','nickname':'Tina','submission_key':key}
        first = self.client.post('/submit', data=payload).json
        conflict = self.client.post('/submit', data={**payload,'drink':'americano'})
        self.assertEqual(conflict.status_code, 409)
        again = self.client.post('/submit', data=payload).json
        self.assertEqual(first['order_id'], again['order_id'])
        second = self.client.post('/submit', data={**payload,'submission_key':str(uuid4())}).json
        self.assertNotEqual(first['order_id'], second['order_id'])
        invalid = self.client.post('/submit', data={**payload,'submission_key':'invalid'})
        self.assertEqual(invalid.status_code, 400)

    def test_explanation_is_saved_not_recomputed_on_retry_or_lookup(self):
        self.seed_track()
        payload = {'drink':'latte','nickname':'Tina','submission_key':str(uuid4())}
        first = self.client.post('/submit', data=payload).json
        reason = first['recommendation']['explanation']
        self.assertEqual(reason['score'], .75)
        self.assertIn('warm and bright', reason['text'])
        with closing(connect(self.database)) as c, c:
            c.execute('UPDATE track_tag SET intensity=0')
        retry = self.client.post('/submit', data=payload).json
        restored = self.client.get(f"/orders/{first['order_id']}").json
        self.assertEqual(retry['recommendation']['explanation'], reason)
        self.assertEqual(restored['recommendation']['explanation'], reason)

    def test_five_distinct_concurrent_requests_remain_unique(self):
        self.seed_track()
        def send(index):
            with self.module.app.test_client() as client:
                response = client.post('/submit', data={'drink':'latte','nickname':f'Customer {index}','submission_key':str(uuid4())})
                return response.status_code, response.json['order_id']
        with ThreadPoolExecutor(max_workers=5) as pool:
            replies = list(pool.map(send, range(5)))
        self.assertTrue(all(code == 200 for code, _ in replies))
        self.assertEqual(len({order for _, order in replies}), 5)
        status = self.client.get('/staff/status').json
        self.assertEqual(len(status['queue']), 5)
        self.assertEqual(status['playback']['waiting_count'], 5)


class MigrationTests(unittest.TestCase):
    def test_v2_backup_preserves_all_existing_orders_and_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'v2.db'
            initialize_database(database)
            order = OrderRepository(database).create('latte', 'Existing customer')
            with closing(connect(database)) as c, c:
                c.execute("INSERT INTO track(title,file_path,is_approved) VALUES ('Existing track','song.mp3',1)")
                c.execute('INSERT INTO music_request(order_id,track_id) VALUES (?,1)', (order.order_id,))
                c.execute('DROP INDEX orders_submission_key')
                c.execute('ALTER TABLE orders DROP COLUMN submission_key')
                c.execute('ALTER TABLE orders DROP COLUMN recommendation_details')
                c.execute('PRAGMA user_version=2')
                old_order = tuple(c.execute('SELECT * FROM orders').fetchone())
                old_request = tuple(c.execute('SELECT * FROM music_request').fetchone())
            backup = initialize_database(database)
            with closing(connect(backup)) as c:
                self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0], 2)
            with closing(connect(database)) as c:
                self.assertEqual(tuple(c.execute('SELECT * FROM orders').fetchone())[:-2], old_order)
                self.assertEqual(tuple(c.execute('SELECT * FROM music_request').fetchone()), old_request)
                self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0], 3)
                self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_backup_migration_and_repeat_preserve_old_order(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'legacy.db'
            with closing(sqlite3.connect(database)) as c, c:
                c.execute('CREATE TABLE orders (id INTEGER PRIMARY KEY AUTOINCREMENT, drink TEXT NOT NULL, nickname TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)')
                c.execute("INSERT INTO orders VALUES (42, 'latte', 'Old order', '2026-09-29 12:00:00')")
            backup = initialize_database(database)
            self.assertTrue(backup.is_file())
            with closing(connect(backup)) as c:
                self.assertNotIn('ambience', {r['name'] for r in c.execute('PRAGMA table_info(orders)')})
                self.assertEqual(c.execute('SELECT COUNT(*) FROM orders').fetchone()[0], 1)
            order = OrderRepository(database).get(42)
            self.assertEqual(order.nickname, 'Old order')
            self.assertEqual(order.created_at, '2026-09-29 12:00:00')
            self.assertIsNotNone(order.drink_id)
            self.assertIsNone(order.ambience)
            self.assertIsNone(initialize_database(database))
            self.assertGreater(OrderRepository(database).create('latte', 'New').order_id, 42)
            with closing(connect(database)) as c:
                self.assertEqual(len(c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()), 5)
                self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(), [])
