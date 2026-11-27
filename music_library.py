"""Import a user-reviewed JSON music manifest. No recommendations are generated here."""
from contextlib import closing
from pathlib import Path
import argparse
import json
import math

from database import connect, initialize_database
from models import Track

PROJECT_DIR = Path(__file__).resolve().parent


class MusicLibrary:
    def __init__(self, database_path):
        self.database_path = database_path

    def tracks(self, approved_only=True):
        with closing(connect(self.database_path)) as connection:
            rows = connection.execute(
                'SELECT * FROM track WHERE is_approved = 1 ORDER BY track_id'
                if approved_only else 'SELECT * FROM track ORDER BY track_id'
            ).fetchall()
            tags = {}
            for row in connection.execute('SELECT * FROM track_tag'):
                tags.setdefault(row['track_id'], {})[row['tag_name']] = row['intensity']
            return [Track(row['track_id'], row['title'], row['artist'], row['file_path'],
                          row['is_approved'], tags.get(row['track_id'], {})) for row in rows]


    def available_tracks(self, audio_dir):
        """Approved records whose file resolves inside the local audio directory."""
        root = Path(audio_dir).resolve()
        available = []
        for track in self.tracks():
            path = (root / track.file_path).resolve()
            if not Path(track.file_path).is_absolute() and path.is_relative_to(root) and path.is_file():
                available.append(track)
        return available


def read_manifest(manifest_path, audio_dir):
    """Validate the whole input before writing anything to the library."""
    values = json.loads(Path(manifest_path).read_text(encoding='utf-8'))
    if not isinstance(values, list):
        raise ValueError('The manifest must be a JSON list.')
    root = Path(audio_dir).resolve()
    records = []
    seen = set()
    for record in values:
        if not isinstance(record, dict):
            raise ValueError('Each track must be a JSON object.')
        title = record.get('title')
        filename = record.get('file')
        artist = record.get('artist', '')
        approved = record.get('approved', False)
        tags = record.get('tags', {})
        if not isinstance(title, str) or not title.strip():
            raise ValueError('Each track needs a title.')
        if not isinstance(filename, str) or not filename.strip():
            raise ValueError('Each track needs a relative audio filename.')
        if Path(filename).is_absolute():
            raise ValueError('Audio filenames must be relative to the audio folder.')
        audio_file = (root / filename).resolve()
        if not audio_file.is_relative_to(root) or not audio_file.is_file():
            raise ValueError(f'Audio file is missing or outside the audio folder: {filename}')
        relative = audio_file.relative_to(root).as_posix()
        if relative in seen:
            raise ValueError(f'Duplicate audio file in manifest: {filename}')
        seen.add(relative)
        if not isinstance(artist, str) or type(approved) is not bool:
            raise ValueError('Artist must be text and approved must be true or false.')
        if not isinstance(tags, dict):
            raise ValueError('Tags must be an object mapping names to intensities.')
        for name, intensity in tags.items():
            if not isinstance(name, str) or not name or name != name.strip():
                raise ValueError('Tag names must be non-empty text without outer spaces.')
            if type(intensity) not in (int, float) or not math.isfinite(intensity) or not 0 <= intensity <= 1:
                raise ValueError('Tag intensities must be finite numbers between 0 and 1.')
        records.append((title.strip(), artist.strip(), relative, approved, tags))
    return records


def import_manifest(manifest_path, database_path, audio_dir):
    records = read_manifest(manifest_path, audio_dir)
    initialize_database(database_path)
    with closing(connect(database_path)) as connection, connection:
        for title, artist, filename, approved, tags in records:
            connection.execute('''INSERT INTO track (title, artist, file_path, is_approved)
                VALUES (?, ?, ?, ?) ON CONFLICT(file_path) DO UPDATE SET
                title=excluded.title, artist=excluded.artist, is_approved=excluded.is_approved''',
                (title, artist, filename, int(approved)))
            track_id = connection.execute('SELECT track_id FROM track WHERE file_path = ?',
                                          (filename,)).fetchone()['track_id']
            connection.execute('DELETE FROM track_tag WHERE track_id = ?', (track_id,))
            connection.executemany('INSERT INTO track_tag VALUES (?, ?, ?)',
                                   [(track_id, name, value) for name, value in tags.items()])
    return len(records)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Import reviewed music metadata and check that files exist.')
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--database', type=Path, default=PROJECT_DIR / 'cafe_music.db')
    parser.add_argument('--audio-dir', type=Path, default=PROJECT_DIR / 'audio')
    args = parser.parse_args()
    try:
        count = import_manifest(args.manifest, args.database, args.audio_dir)
    except (ValueError, OSError) as error:
        parser.exit(1, f'Import failed: {error}\n')
    print(f'Imported {count} track record(s). This checks files and metadata, not audio decoding or recommendation quality.')
