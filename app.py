import os
import atexit
from threading import Lock
from pathlib import Path
from functools import wraps
from ipaddress import ip_address
from secrets import token_urlsafe, compare_digest
from uuid import UUID
from urllib.parse import urlsplit

from flask import Flask, jsonify, render_template, request

from audio_player import AudioPlaybackError, play_test_audio, stop_test_audio
from database import AMBIENCES, initialize_database
from order_repository import OrderRepository, SubmissionConflict
from music_library import MusicLibrary
from recommendation import RecommendationService
from playback import PlaybackWorker, PlaybackRepository

app = Flask(__name__)
DATABASE = Path(os.environ.get('CAFE_MUSIC_DATABASE', Path(__file__).with_name('cafe_music.db')))
AUDIO_DIRECTORY = Path(os.environ.get('CAFE_MUSIC_AUDIO_DIR', Path(__file__).parent / 'audio'))

app.config['PLAYBACK_ENABLED'] = os.environ.get('CAFE_MUSIC_PLAYBACK', '1') != '0'
_playback_worker = None
_worker_lock = Lock()
_staff_token = token_urlsafe(32)


def is_local_staff():
    # Direct local access only; never trust a client-supplied forwarding header.
    try:
        return (ip_address(request.remote_addr).is_loopback
                and urlsplit(request.host_url).hostname in {'localhost', '127.0.0.1', '::1'})
    except (ValueError, TypeError):
        return False


def staff_only(view):
    @wraps(view)
    def protected(*args, **kwargs):
        if not is_local_staff():
            return jsonify(error='Open the staff page on the café computer using localhost.'), 403
        if request.method == 'POST':
            token = request.headers.get('X-Staff-Token', '')
            origin = request.headers.get('Origin')
            if (not compare_digest(token.encode(), _staff_token.encode())
                    or (origin and origin != request.host_url.rstrip('/'))):
                return jsonify(error='Reload the staff page before using the controls.'), 403
        return view(*args, **kwargs)
    return protected


def ensure_worker():
    global _playback_worker
    if not app.config['PLAYBACK_ENABLED']:
        return None
    with _worker_lock:
        if _playback_worker is None:
            _playback_worker = PlaybackWorker(DATABASE, AUDIO_DIRECTORY)
            atexit.register(_playback_worker.stop)
        _playback_worker.start()
        return _playback_worker


def playback_status(order_id=None):
    data = PlaybackRepository(DATABASE).status(order_id)
    worker = _playback_worker
    data['enabled'] = app.config['PLAYBACK_ENABLED']
    data['worker_running'] = bool(worker and (worker.running or worker.another_worker))
    data['error'] = worker.last_error if worker else None
    data['paused'] = Path(DATABASE).with_suffix('.playback-paused').exists()
    return data


def order_response(order):
    data = order.to_dict()
    data['playback'] = playback_status(order.order_id)
    return data


@app.route('/status')
def shared_status():
    return jsonify(playback_status())


@app.before_request
def start_playback_worker():
    ensure_worker()


@app.after_request
def prevent_stale_status(response):
    if request.path.startswith(('/staff', '/orders/')) or request.path == '/status':
        response.headers['Cache-Control'] = 'no-store'
    return response


def init_database():
    return initialize_database(DATABASE)


init_database()


@app.route('/')
def home():
    menu = OrderRepository(DATABASE).menu()
    return render_template('index.html', menu=menu, ambiences=AMBIENCES,
                           drink_labels={item['code']: item['name'] for item in menu},
                           local_staff=is_local_staff())


@app.route('/staff')
@staff_only
def staff_page():
    return render_template('staff.html', staff_token=_staff_token,
                           show_test_controls=not app.config['PLAYBACK_ENABLED'])


@app.route('/staff/status')
@staff_only
def staff_status():
    return jsonify(playback=playback_status(), queue=PlaybackRepository(DATABASE).queue())


@app.route('/submit', methods=['POST'])
def submit():
    drink = request.form.get('drink', '').strip()
    nickname = request.form.get('nickname', '').strip()
    ambience = request.form.get('ambience', '').strip() or None
    submission_key = request.form.get('submission_key', '').strip() or None
    if submission_key:
        try:
            submission_key = str(UUID(submission_key))
        except ValueError:
            return jsonify(error='Invalid submission key. Reload the order page.'), 400
    if not nickname:
        return jsonify(error='Nickname is required.'), 400
    if ambience is not None and ambience not in AMBIENCES:
        return jsonify(error='Please select an ambience from the list or leave it unset.'), 400
    try:
        tracks = MusicLibrary(DATABASE).available_tracks(AUDIO_DIRECTORY)
        track, explanation = RecommendationService().select_with_explanation(tracks, drink, ambience)
        order = OrderRepository(DATABASE).create(
            drink, nickname, ambience, recommended_track_id=track.track_id if track else None,
            submission_key=submission_key, recommendation_details=explanation)
    except SubmissionConflict as error:
        return jsonify(error=str(error)), 409
    except ValueError as error:
        return jsonify(error=str(error)), 400
    return jsonify(**order_response(order), audio_started=False)


@app.route('/test-audio', methods=['POST'])
@staff_only
def test_audio():
    if app.config['PLAYBACK_ENABLED']:
        return jsonify(error='The shared player is controlled by the music queue.'), 409
    try:
        play_test_audio()
    except (FileNotFoundError, AudioPlaybackError, ImportError):
        app.logger.exception('Could not play the test audio')
        return jsonify(error='Test audio could not start. The order records are unaffected.'), 503
    return jsonify(audio_started=True)


@app.route('/orders/<int:order_id>')
def order_detail(order_id):
    order = OrderRepository(DATABASE).get(order_id)
    if order is None:
        return jsonify(error='Order not found.'), 404
    return jsonify(**order_response(order))


@app.route('/stop-audio', methods=['POST'])
@staff_only
def stop_audio():
    if app.config['PLAYBACK_ENABLED']:
        worker = ensure_worker()
        worker.set_paused(True)
        return jsonify(stopped=True, playback=playback_status())
    stop_test_audio()
    return jsonify(stopped=True)


@app.route('/resume-audio', methods=['POST'])
@staff_only
def resume_audio():
    if not app.config['PLAYBACK_ENABLED']:
        return jsonify(error='Automatic playback is disabled.'), 409
    ensure_worker().set_paused(False)
    return jsonify(playback=playback_status())


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--lan', action='store_true', help='Allow devices on the same network to connect')
    args = parser.parse_args()
    ensure_worker()
    app.run(host='0.0.0.0' if args.lan else '127.0.0.1', port=5001, debug=False)
