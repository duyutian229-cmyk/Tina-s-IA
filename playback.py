"""One background FIFO player for the cafe's shared speaker."""
from contextlib import closing
import fcntl
import logging
from pathlib import Path
from threading import Event, Lock, Thread

from audio_player import AudioPlayer
from database import connect

logger = logging.getLogger(__name__)


class PlaybackRepository:
    def __init__(self, database_path):
        self.database_path = database_path

    def recover(self):
        # Only the worker holding the process lock may recover an interrupted turn.
        with closing(connect(self.database_path)) as c, c:
            c.execute("UPDATE music_request SET status='waiting', started_at=NULL WHERE status='playing'")

    def queue(self):
        with closing(connect(self.database_path)) as c:
            rows = c.execute('''SELECT music_request.request_id, music_request.order_id,
                music_request.status, music_request.submitted_at, music_request.error_message,
                track.title, orders.nickname FROM music_request JOIN track USING(track_id)
                JOIN orders ON orders.id=music_request.order_id
                WHERE status IN ('playing','waiting','failed')
                ORDER BY CASE status WHEN 'playing' THEN 0 WHEN 'waiting' THEN 1 ELSE 2 END,
                    submitted_at, request_id LIMIT 100''').fetchall()
        return [dict(row) for row in rows]

    def claim_next(self):
        with closing(connect(self.database_path)) as c, c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute("SELECT 1 FROM music_request WHERE status='playing'").fetchone():
                return None
            row = c.execute('''SELECT music_request.*, track.file_path, track.is_approved
                FROM music_request JOIN track USING (track_id)
                WHERE status='waiting' ORDER BY submitted_at, request_id LIMIT 1''').fetchone()
            if row is None:
                return None
            c.execute("UPDATE music_request SET status='playing', started_at=CURRENT_TIMESTAMP, error_message=NULL WHERE request_id=?",
                      (row['request_id'],))
            return dict(row)

    def finish(self, request_id, error=None):
        with closing(connect(self.database_path)) as c, c:
            c.execute('''UPDATE music_request SET status=?, completed_at=CURRENT_TIMESTAMP,
                error_message=? WHERE request_id=? AND status='playing' ''',
                ('failed' if error else 'completed', error, request_id))

    def release(self, request_id):
        with closing(connect(self.database_path)) as c, c:
            c.execute("UPDATE music_request SET status='waiting', started_at=NULL WHERE request_id=? AND status='playing'",
                      (request_id,))

    def status(self, order_id):
        with closing(connect(self.database_path)) as c, c:
            c.execute('BEGIN')
            current = c.execute('''SELECT music_request.request_id, music_request.order_id,
                track.track_id, track.title, orders.nickname FROM music_request
                JOIN track USING (track_id) JOIN orders ON orders.id=music_request.order_id
                WHERE status='playing' LIMIT 1''').fetchone()
            own = c.execute('''SELECT request_id, status, submitted_at, started_at,
                completed_at, error_message FROM music_request WHERE order_id=?''', (order_id,)).fetchone()
            position = None
            if own is not None and own['status'] == 'waiting':
                position = c.execute('''SELECT COUNT(*) FROM music_request WHERE status='waiting'
                    AND (submitted_at < ? OR (submitted_at = ? AND request_id <= ?))''',
                    (own['submitted_at'], own['submitted_at'], own['request_id'])).fetchone()[0]
            waiting = c.execute("SELECT COUNT(*) FROM music_request WHERE status='waiting'").fetchone()[0]
        return {'current_track': dict(current) if current else None,
                'request': dict(own) if own else None,
                'queue_position': position, 'waiting_count': waiting}


class PlaybackWorker:
    def __init__(self, database_path, audio_dir, player=None, interval=0.2):
        self.repository = PlaybackRepository(database_path)
        self.database_path = Path(database_path)
        self.audio_dir = Path(audio_dir).resolve()
        self.player = player if player is not None else AudioPlayer()
        self.interval = interval
        self.current = None
        self.last_error = None
        self.another_worker = False
        self._stop = Event()
        self._start_lock = Lock()
        self._control_lock = Lock()
        self._thread = None
        self._lock_file = None

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    @property
    def paused(self):
        return self.database_path.with_suffix('.playback-paused').exists()

    def set_paused(self, paused):
        with self._control_lock:
            flag = self.database_path.with_suffix('.playback-paused')
            if paused:
                flag.touch()
                self._pause_current()
            else:
                flag.unlink(missing_ok=True)

    def _pause_current(self):
        self._stop_audio()
        if self.current is not None:
            self.repository.release(self.current['request_id'])
            self.current = None

    def start(self):
        with self._start_lock:
            if self.running:
                return True
            if self.last_error:
                return False
            lock = self.database_path.with_suffix('.playback.lock').open('a+')
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                lock.close()
                self.another_worker = True
                return False
            self.another_worker = False
            self._lock_file = lock
            try:
                self.repository.recover()
                self._stop.clear()
                self._thread = Thread(target=self._run, name='cafe-playback', daemon=True)
                self._thread.start()
            except Exception:
                self._unlock()
                raise
            return True

    def tick(self):
        """Advance one playback step; also allows deterministic tests with a fake player."""
        with self._control_lock:
            if self.paused:
                self._pause_current()
                return
            self._tick()

    def _tick(self):
        if self.current is not None:
            try:
                if self.player.is_busy():
                    return
                self.repository.finish(self.current['request_id'])
            except Exception:
                logger.exception('Playback failed while checking the current track')
                self._stop_audio()
                self.repository.finish(self.current['request_id'], 'Audio playback failed.')
            self.current = None
        request = self.repository.claim_next()
        if request is None:
            return
        self.current = request
        try:
            path = (self.audio_dir / request['file_path']).resolve()
            if (not request['is_approved'] or Path(request['file_path']).is_absolute()
                    or not path.is_relative_to(self.audio_dir) or not path.is_file()):
                raise ValueError('The approved audio file is unavailable.')
            self.player.play(path)
        except Exception:
            logger.exception('Could not start request %s', request['request_id'])
            self._stop_audio()
            self.repository.finish(request['request_id'], 'This track could not be played.')
            self.current = None

    def _stop_audio(self):
        try:
            self.player.stop()
        except Exception:
            logger.exception('Could not stop the audio device')

    def _run(self):
        try:
            while not self._stop.is_set():
                self.tick()
                self._stop.wait(self.interval)
        except Exception:
            logger.exception('The playback worker stopped unexpectedly')
            self.last_error = 'Music playback is temporarily unavailable.'
        finally:
            try:
                self._stop_audio()
                if self.current is not None:
                    self.repository.release(self.current['request_id'])
                    self.current = None
            finally:
                self._unlock()

    def _unlock(self):
        if self._lock_file is not None:
            fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_UN)
            self._lock_file.close()
            self._lock_file = None

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3)
