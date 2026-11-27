"""SQLite schema setup and a backwards-compatible first migration."""
from contextlib import closing
from pathlib import Path
from uuid import uuid4
import sqlite3

DRINKS = [('latte', 'Latte'), ('americano', 'Americano'), ('cold_brew', 'Cold Brew')]
AMBIENCES = {'calm': 'Calm', 'warm': 'Warm', 'bright': 'Bright'}


def connect(database_path):
    connection = sqlite3.connect(database_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys = ON')
    return connection


def initialize_database(database_path, backup_dir=None):
    """Back up an existing prototype before adding fields and related tables."""
    database_path = Path(database_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    backup_path = None
    with closing(connect(database_path)) as connection:
        version = connection.execute('PRAGMA user_version').fetchone()[0]
        if version > 3:
            raise RuntimeError('This database was created by a newer schema version.')
        if version == 3:
            return None
        has_orders = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='orders'"
        ).fetchone()
        if has_orders:
            folder = Path(backup_dir) if backup_dir else database_path.parent / 'local-notes' / 'backups'
            folder.mkdir(parents=True, exist_ok=True)
            backup_path = folder / f'{database_path.stem}-before-schema-v3-{uuid4().hex[:10]}.db'
            with closing(sqlite3.connect(backup_path)) as backup:
                connection.backup(backup)
        with connection:
            connection.execute('BEGIN')
            connection.execute('''CREATE TABLE IF NOT EXISTS drink (
                drink_id INTEGER PRIMARY KEY,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL
            )''')
            connection.executemany('INSERT OR IGNORE INTO drink (code, name) VALUES (?, ?)', DRINKS)
            connection.execute('''CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                drink TEXT NOT NULL,
                nickname TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                drink_id INTEGER REFERENCES drink(drink_id),
                ambience TEXT,
                weather_code TEXT
            )''')
            columns = {row['name'] for row in connection.execute('PRAGMA table_info(orders)')}
            for name, definition in [
                ('drink_id', 'INTEGER REFERENCES drink(drink_id)'),
                ('ambience', 'TEXT'), ('weather_code', 'TEXT'),
                ('submission_key', 'TEXT'), ('recommendation_details', 'TEXT'),
            ]:
                if name not in columns:
                    connection.execute(f'ALTER TABLE orders ADD COLUMN {name} {definition}')
            connection.execute('CREATE UNIQUE INDEX IF NOT EXISTS orders_submission_key ON orders(submission_key)')
            # Keep old IDs, timestamps and drink text. Unknown historical drinks remain intact.
            connection.execute('''UPDATE orders SET drink_id = (
                SELECT drink_id FROM drink WHERE code = orders.drink
            ) WHERE drink_id IS NULL''')
            connection.execute('''CREATE TABLE IF NOT EXISTS track (
                track_id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                artist TEXT NOT NULL DEFAULT '',
                file_path TEXT NOT NULL UNIQUE,
                is_approved INTEGER NOT NULL DEFAULT 0 CHECK (is_approved IN (0, 1))
            )''')
            connection.execute('''CREATE TABLE IF NOT EXISTS track_tag (
                track_id INTEGER NOT NULL REFERENCES track(track_id),
                tag_name TEXT NOT NULL,
                intensity REAL NOT NULL CHECK (intensity >= 0 AND intensity <= 1),
                PRIMARY KEY (track_id, tag_name)
            )''')
            connection.execute('''CREATE TABLE IF NOT EXISTS music_request (
                request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL UNIQUE REFERENCES orders(id),
                track_id INTEGER NOT NULL REFERENCES track(track_id),
                status TEXT NOT NULL DEFAULT 'waiting'
                    CHECK (status IN ('waiting', 'playing', 'completed', 'failed')),
                priority REAL NOT NULL DEFAULT 0,
                submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                started_at TEXT,
                completed_at TEXT,
                error_message TEXT
            )''')
            request_columns = {row['name'] for row in connection.execute('PRAGMA table_info(music_request)')}
            if 'error_message' not in request_columns:
                connection.execute('''CREATE TABLE music_request_v2 (
                    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id INTEGER NOT NULL UNIQUE REFERENCES orders(id),
                    track_id INTEGER NOT NULL REFERENCES track(track_id),
                    status TEXT NOT NULL DEFAULT 'waiting'
                        CHECK (status IN ('waiting', 'playing', 'completed', 'failed')),
                    priority REAL NOT NULL DEFAULT 0,
                    submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    started_at TEXT, completed_at TEXT, error_message TEXT
                )''')
                connection.execute('''INSERT INTO music_request_v2
                    (request_id,order_id,track_id,status,priority,submitted_at,started_at,completed_at)
                    SELECT request_id,order_id,track_id,status,priority,submitted_at,started_at,completed_at
                    FROM music_request''')
                connection.execute('DROP TABLE music_request')
                connection.execute('ALTER TABLE music_request_v2 RENAME TO music_request')
            connection.execute('PRAGMA user_version = 3')
    return backup_path
