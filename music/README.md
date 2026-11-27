# Music library preparation

Four user-selected MP3 files are described in `library.json`. Audio copies live under `audio/library/` and are excluded from Git; the metadata is tracked. `library.example.json` remains illustrative.

1. Put your selected audio files inside `audio/` (OGG is suitable for the existing player).
2. Copy `library.example.json` to a working manifest and replace the example with one object per track.
3. Set `title`, `artist` and `file`. The filename is relative to `audio/`, such as `my_song.ogg` or `jazz/my_song.ogg`.
4. Set `approved` to `true` only for a track you have chosen for the cafe. Omitted approval defaults to false.
5. Supply metadata in `tags`, using numbers from 0 to 1. The current labels are calm, warm and bright. The drink associations are defined separately in `recommendation.py`.
6. Import when the manifest and files are ready:

```bash
.venv/bin/python music_library.py music/my_library.json
```

The importer checks the entire manifest before writing tracks. Missing files, paths outside the audio folder, duplicate file entries and invalid intensities are rejected. Re-importing the same relative filename updates that track and replaces its tags without creating a duplicate. Importing metadata does not test whether pygame can decode a file or how good a recommendation would be.

Track file paths are stored relative to `audio/` for portability. `MusicLibrary.tracks()` returns approved track objects by default. The recommendation service ranks these records and saves a selected track through MUSIC_REQUEST when a new order is submitted. A single background worker plays saved requests in FIFO order through the server computer's speaker.

Schema upgrades back up an existing database under `local-notes/backups/`. Old order IDs, drink text and timestamps are retained; `drink_id` is filled for known menu drinks. The old `orders.id` and text `drink` columns remain for compatibility, so the implemented schema has not yet become an exact copy of the target ERD. New orders use both drink text and a foreign key.

For isolated checks:

```bash
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -v
```

`CAFE_MUSIC_DATABASE` can point the server at a separate demonstration database. Automatic playback is enabled by default. Set `CAFE_MUSIC_PLAYBACK=0` to disable the worker for metadata/UI tests; development test-audio controls then appear on the local staff page. In normal mode the fixed test-audio endpoint rejects requests. Speaker controls are now on `/staff`, available only through localhost on the café computer.


## User ratings and initial recommendation rule

Tina provided these ratings on 27 November 2026, in the order **calm, warm, bright**, using 0–2. `library.json` divides each value by two to match the database's 0–1 intensity scale. Titles remain Song 1–4 because these are the user's supplied identifiers; artist names have not been invented.

| Track | Original ratings | Stored intensities |
| --- | --- | --- |
| Song 1 | 1, 0, 1 | 0.5, 0, 0.5 |
| Song 2 | 2, 0, 0 | 1, 0, 0 |
| Song 3 | 1, 1, 1 | 0.5, 0.5, 0.5 |
| Song 4 | 0, 1, 2 | 0, 0.5, 1 |

The drink profile is the mean intensity of the user-selected tags: Latte uses warm and bright; Americano uses calm and bright; Cold Brew uses calm. With no optional ambience, the drink score is used alone. If an ambience is supplied, the initial implementation gives drink match and ambience match equal weight (0.5 each). These factor weights are an implementation starting point, not a preference supplied by Tina, and remain adjustable.

Higher scores rank first; ties to twelve decimal places use ascending track ID. With this four-track library, Americano without an ambience gives all four tracks 0.5; Song 1 wins the tie. Latte selects Song 4 and Cold Brew selects Song 2. Missing tags contribute zero. Only approved records with existing in-folder files are candidates. Import validates metadata; the separate MP3 compatibility check used pygame 2.6.1 with a dummy audio driver, not audible speaker output.

Selected track IDs persist in MUSIC_REQUEST, initially in waiting state. Reloading an order retrieves its stored selection and does not run a new recommendation or create another request. Historical orders without a request remain unchanged. Empty or unavailable libraries still allow order storage, with no recommendation and no music request. The scorer does not start or interrupt audio; the shared worker handles playback separately.


## Shared-speaker playback

Run `python app.py --lan` in the project environment with Flask and pygame installed. Songs play on the server computer, not in each customer browser. The current implementation plays each full track once, then advances automatically. Requests are ordered by submission time, then request ID. Even if consecutive orders select the same track, each gets its own turn. The `priority` field remains available for the planned priority/aging scheduler; it is not used by this FIFO baseline.

`GET /status` returns current track and waiting count. `GET /orders/<id>` additionally returns that order's request state and its position among waiting requests (1 means next after the current song). The page polls every second, keeps the order URL across refreshes, and reports connection failures. States are waiting, playing, completed, or failed. Schema v2 adds failed/error details while backing up and preserving existing records. No request is created for an order without an available approved track.

A database transaction claims each next request. A process file lock prevents two local server processes using the same database from owning the player simultaneously. On restart the lock owner puts an interrupted playing request back at the front of the FIFO queue; that song restarts from its beginning. Order lookup does not create requests. Missing, unapproved, outside-folder or undecodable files fail only their own request and the worker continues. Unexpected database/worker errors are reported as unavailable; restarting the server permits recovery.

Automated checks use isolated databases and fake players. The browser integration additionally uses pygame with SDL's dummy audio driver and short generated WAV files to check five complete turns, live status and refresh behavior; this verifies playback state transitions, not audible output. Actual speaker volume/output and the four full-length MP3s still need Tina's listening check.


### Turning music off

The local staff speaker card includes **Turn off music / 关闭音乐** and **Resume music / 恢复播放**. `POST /stop-audio` stops the active song and pauses the entire queue, returning the interrupted request to waiting. Orders are retained; new orders can still be submitted. The local `.playback-paused` flag is excluded from Git and keeps music off across page refreshes and server restarts. Only `POST /resume-audio` clears it; the interrupted song starts again from the beginning. Both the staff page and control endpoints require a loopback client address and a localhost/loopback Host. No forwarded-address headers are trusted. Mutating control calls require the per-process token rendered in the staff page; another Origin is rejected. Reload the staff page if the server has restarted. This local-only approach does not implement remote staff accounts.


## Retry-safe orders and saved reasons (schema v3)

The customer page assigns a UUID to each new submission attempt. The pending UUID and original form values are saved in that browser tab's session storage until the server confirms success. If the response is lost after an insert, retrying (including after reload) submits the same UUID and retrieves the same order. The fields stay locked while confirmation is unknown; explicit validation errors unlock them. A successful submission clears the pending attempt so a deliberately new order gets a new UUID. If browser storage is blocked, in-memory retry protection survives only until reload.

`OrderRepository.create()` uses `BEGIN IMMEDIATE` to check the key and create the order/request in one transaction. `orders.submission_key` has a unique index; reusing a key with changed drink/nickname/ambience returns HTTP 409. Requests without a key remain accepted for compatibility and are not deduplicated. UI protection addresses retries of one attempt, not intentional spam/new keys.

Each new recommendation also saves `orders.recommendation_details` as JSON: selected factor values, score, weights, available-candidate count, tie count and a readable reason. Retrieval uses that snapshot instead of recalculating historical scores. Old records have no explanation and display “not recorded”; no invented historical score is added. Schema v3 backs up and retains previous orders and requests before adding these nullable fields.

The staff page shows up to 100 active/failed requests. Customer pages show their saved reason and match score but no speaker-control buttons. A customer-page link to staff controls appears only when opened locally on the café computer. Priority/aging remains pending a justified base-priority policy.
