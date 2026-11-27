from importlib import import_module
from pathlib import Path
from threading import Lock

TEST_AUDIO = Path(__file__).parent / 'audio' / 'test.ogg'
_player_lock = Lock()
_pygame = None


class AudioPlaybackError(Exception):
    """A playback failure that the HTTP handler can report without losing an order."""


def play_test_audio():
    """Load the audio dependency only when the development control is used."""
    global _pygame
    if not TEST_AUDIO.is_file():
        raise FileNotFoundError(f'Audio file not found: {TEST_AUDIO}')
    with _player_lock:
        if _pygame is None:
            _pygame = import_module('pygame')
        try:
            if not _pygame.mixer.get_init():
                _pygame.mixer.init()
            _pygame.mixer.music.load(str(TEST_AUDIO))
            _pygame.mixer.music.play(loops=-1)
        except _pygame.error as error:
            raise AudioPlaybackError('Test audio could not play.') from error


def stop_test_audio():
    with _player_lock:
        if _pygame is not None and _pygame.mixer.get_init():
            _pygame.mixer.music.stop()


class AudioPlayer:
    """Finite playback for the single shared speaker, controlled by PlaybackWorker."""

    def play(self, file_path):
        global _pygame
        with _player_lock:
            if _pygame is None:
                _pygame = import_module('pygame')
            try:
                if not _pygame.mixer.get_init():
                    _pygame.mixer.init()
                _pygame.mixer.music.load(str(file_path))
                _pygame.mixer.music.play(loops=0)
            except _pygame.error as error:
                raise AudioPlaybackError('The selected track could not play.') from error

    def is_busy(self):
        with _player_lock:
            return bool(_pygame is not None and _pygame.mixer.get_init()
                        and _pygame.mixer.music.get_busy())

    def stop(self):
        stop_test_audio()
