# Café Music — CS IA

A local-network café prototype: customers submit a drink, nickname and optional ambience; the server recommends an approved local track and queues one playback turn through the café computer's speaker.

## Current features

- Latte, Americano and Cold Brew menu; required nickname and optional calm/warm/bright preference.
- SQLite order storage, stable order numbers and retrieval after restart.
- Music-library JSON import, approved-track filtering and weighted tag matching.
- Saved recommendation reason and score; deterministic track-ID tie-breaking.
- UUID-based submission retries that do not create duplicate orders or playback requests.
- One FIFO worker for full-track playback, queue positions and automatic browser status updates.
- Local staff page with off/resume controls, waiting requests and playback failures.
- Database migration backups, interrupted-playback recovery and isolated automated tests.

Priority scheduling with aging, weather integration, feedback and online learning are **not implemented**. The current scheduler uses submission time then request ID. Actual multi-device LAN timing and speaker listening checks require separate testing.

## Setup and run

The playback process lock uses `fcntl`, so this version targets macOS/Linux. Automated checks have run on Python 3.12 with the versions in `requirements.txt`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Audio files and the local database are intentionally excluded from Git. To use Tina's four-track manifest, copy your local `song1.mp3` through `song4.mp3` into `audio/library/`, then import:

```bash
python music_library.py music/library.json
```

For different tracks, prepare a manifest using [the library instructions](music/README.md) and import it instead. Without available approved audio files, orders can still be saved but no music request is created.

To start with music **off**, create the pause marker before starting the server:

```bash
python -c 'from pathlib import Path; Path("cafe_music.playback-paused").touch()'
python app.py --lan
```

- Customer page on the computer: <http://127.0.0.1:5001/>
- Staff controls on the computer: <http://127.0.0.1:5001/staff>
- Customer phones: use `http://<computer-LAN-IP>:5001/` on the same Wi-Fi.

Staff controls require direct localhost access on the server computer. Customer phones cannot stop or resume the shared speaker. The customer page provides a staff link when accessed locally. Turning music off pauses the queue and retains orders; refreshing, restarting or adding orders does not resume it. Explicit resume restarts an interrupted song from its beginning. Audio plays on the computer, not in customer browsers. Use Ctrl+C to stop the server.

For isolated metadata/UI checks, set `CAFE_MUSIC_PLAYBACK=0`; the local staff page then exposes development test-audio controls. `CAFE_MUSIC_DATABASE` and `CAFE_MUSIC_AUDIO_DIR` select alternate database/audio locations.

## Tests

```bash
python -W error::ResourceWarning -m unittest discover -s tests -v
```

The 40 automated tests use temporary databases and fake audio; they do not play music through the real speaker. Coverage includes recommendation, migrations, FIFO turns and failure recovery, pause persistence, concurrent submissions/retries, stored reasons and staff access restrictions. Separate local browser integration has also checked response-loss/reload retries, mobile layouts and five complete playback turns using generated WAV files and SDL dummy audio output.

## Code map

| File | Purpose |
| --- | --- |
| `app.py` | Flask routes, input validation and staff access |
| `models.py` | Order and track objects |
| `database.py` | SQLite connections, schema upgrades and backups |
| `order_repository.py` | Order persistence and retry deduplication |
| `music_library.py` | Validated manifest import and available-track loading |
| `recommendation.py` | Weighted scoring and explanation snapshots |
| `playback.py` | FIFO queue transactions and background playback worker |
| `audio_player.py` | pygame audio adapter |
| `templates/` | Customer and staff pages |
| `tests/` | Isolated automated checks |

`experiment2_sqlite.py` and `experiment3_audio.py` are earlier learning experiments, not the application entry point. Existing planning and criterion files document the IA; proposed designs may include future features. Development assistance and verification limits are recorded in `Plan/05_开发日志.md`.
