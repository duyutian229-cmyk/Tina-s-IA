from contextlib import closing
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from database import connect, initialize_database
from order_repository import OrderRepository
from playback import PlaybackRepository, PlaybackWorker


class FakePlayer:
    def __init__(self):
        self.busy = False
        self.played = []

    def play(self, path):
        self.played.append(path.name)
        self.busy = True

    def is_busy(self):
        return self.busy

    def stop(self):
        self.busy = False


class PlaybackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / 'test.db'
        self.audio = self.root / 'audio'
        self.audio.mkdir()
        initialize_database(self.db)
        self.player = FakePlayer()
        self.worker = PlaybackWorker(self.db, self.audio, self.player, interval=.01)
        self.addCleanup(self.worker.stop)
        self.repository = self.worker.repository
        self.orders = []
        for i in range(5):
            file = f'{i}.mp3'
            (self.audio / file).write_bytes(b'fake audio; no decoder in unit tests')
            with closing(connect(self.db)) as c, c:
                track = c.execute('INSERT INTO track(title,file_path,is_approved) VALUES (?,?,1)', (file, file)).lastrowid
            self.orders.append(OrderRepository(self.db).create('latte', str(i), recommended_track_id=track))

    def status(self, index):
        return self.repository.status(self.orders[index].order_id)

    def test_five_requests_finish_once_in_fifo_order_without_interruption(self):
        self.assertEqual(self.status(4)['queue_position'], 5)
        self.worker.tick()
        self.assertEqual(self.status(0)['request']['status'], 'playing')
        self.assertEqual(self.status(1)['queue_position'], 1)
        for _ in range(3):
            self.worker.tick()
        self.assertEqual(self.player.played, ['0.mp3'])
        for i in range(5):
            self.assertEqual(self.status(i)['request']['status'], 'playing')
            self.player.busy = False
            self.worker.tick()
            self.assertEqual(self.status(i)['request']['status'], 'completed')
        self.assertEqual(self.player.played, [f'{i}.mp3' for i in range(5)])
        self.assertIsNone(self.status(4)['current_track'])
        self.assertEqual(self.status(4)['waiting_count'], 0)

    def test_missing_file_fails_only_its_request_and_queue_continues(self):
        (self.audio / '0.mp3').unlink()
        with patch('playback.logger.exception'):
            self.worker.tick()
        self.assertEqual(self.status(0)['request']['status'], 'failed')
        self.assertTrue(self.status(0)['request']['error_message'])
        self.worker.tick()
        self.assertEqual(self.status(1)['request']['status'], 'playing')

    def test_turn_off_stops_queue_and_persists_until_explicit_resume(self):
        self.worker.tick()
        self.worker.set_paused(True)
        self.assertFalse(self.player.busy)
        self.assertEqual(self.status(0)['request']['status'], 'waiting')
        self.worker.tick()
        self.assertEqual(self.player.played, ['0.mp3'])
        restarted = PlaybackWorker(self.db, self.audio, self.player)
        self.assertTrue(restarted.paused)
        restarted.tick()
        self.assertEqual(self.player.played, ['0.mp3'])
        restarted.set_paused(False)
        restarted.tick()
        self.assertEqual(self.player.played, ['0.mp3', '0.mp3'])
        self.assertEqual(self.status(0)['request']['status'], 'playing')

    def test_audio_errors_do_not_stall_later_requests(self):
        with patch.object(self.player, 'play', side_effect=RuntimeError('decoder')), patch('playback.logger.exception'):
            self.worker.tick()
        self.assertEqual(self.status(0)['request']['status'], 'failed')
        self.worker.tick()
        with patch.object(self.player, 'is_busy', side_effect=RuntimeError('device lost')), patch('playback.logger.exception'):
            self.worker.tick()
        self.assertEqual(self.status(1)['request']['status'], 'failed')
        self.assertEqual(self.status(2)['request']['status'], 'playing')

    def test_revoked_approval_and_path_escape_are_rejected(self):
        with closing(connect(self.db)) as c, c:
            c.execute("UPDATE track SET is_approved=0 WHERE file_path='0.mp3'")
            c.execute("UPDATE track SET file_path='../outside.mp3' WHERE file_path='1.mp3'")
        (self.root / 'outside.mp3').write_bytes(b'outside')
        with patch('playback.logger.exception'):
            self.worker.tick()
            self.worker.tick()
        self.assertEqual(self.status(0)['request']['status'], 'failed')
        self.assertEqual(self.status(1)['request']['status'], 'failed')
        self.assertEqual(self.player.played, [])

    def test_second_repository_cannot_claim_during_playback(self):
        first = self.repository.claim_next()
        self.assertIsNotNone(first)
        self.assertIsNone(PlaybackRepository(self.db).claim_next())
        self.repository.recover()
        self.assertEqual(self.status(0)['request']['status'], 'waiting')
        self.assertEqual(self.repository.claim_next()['request_id'], first['request_id'])

    def test_only_one_worker_owns_speaker_and_shutdown_requeues_current(self):
        self.worker.start()
        deadline = time.monotonic() + 2
        while not self.player.played and time.monotonic() < deadline:
            time.sleep(.01)
        self.assertEqual(self.player.played, ['0.mp3'])
        other_player = FakePlayer()
        other = PlaybackWorker(self.db, self.audio, other_player)
        self.addCleanup(other.stop)
        self.assertFalse(other.start())
        self.assertTrue(other.another_worker)
        self.assertEqual(self.status(0)['request']['status'], 'playing')
        self.assertEqual(other_player.played, [])
        self.worker.stop()
        self.assertEqual(self.status(0)['request']['status'], 'waiting')
        self.assertTrue(other.start())
        other.stop()

    def test_schema_v1_migration_preserves_requests_and_has_backup(self):
        # Reconstruct the previous checked status definition using real existing records.
        before = self.repository.claim_next()
        with closing(connect(self.db)) as c, c:
            c.execute('''CREATE TABLE old_request (
                request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL UNIQUE REFERENCES orders(id),
                track_id INTEGER NOT NULL REFERENCES track(track_id),
                status TEXT NOT NULL DEFAULT 'waiting' CHECK(status IN ('waiting','playing','completed')),
                priority REAL NOT NULL DEFAULT 0, submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                started_at TEXT, completed_at TEXT)''')
            c.execute('''INSERT INTO old_request SELECT request_id,order_id,track_id,status,
                priority,submitted_at,started_at,completed_at FROM music_request''')
            c.execute('DROP TABLE music_request')
            c.execute('ALTER TABLE old_request RENAME TO music_request')
            c.execute('PRAGMA user_version=1')
            original = [tuple(r) for r in c.execute('SELECT * FROM music_request ORDER BY request_id')]
        backup = initialize_database(self.db)
        self.assertTrue(backup.is_file())
        with closing(connect(self.db)) as c:
            after = [tuple(r)[:-1] for r in c.execute('SELECT * FROM music_request ORDER BY request_id')]
            self.assertEqual(original, after)
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0], 3)
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(), [])
        with closing(connect(backup)) as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0], 1)
        self.repository.finish(before['request_id'], 'example failure')
        self.assertEqual(self.status(0)['request']['status'], 'failed')
