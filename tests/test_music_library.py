from contextlib import closing
from pathlib import Path
import json
import sqlite3
import tempfile
import unittest

from database import connect, initialize_database
from music_library import MusicLibrary, import_manifest, read_manifest


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.audio = self.root / 'audio'
        self.audio.mkdir()
        # Deliberately not decoded: these tests check metadata and paths, not real sound.
        (self.audio / 'one.ogg').write_bytes(b'metadata-test-placeholder')
        self.database = self.root / 'test.db'
        self.manifest = self.root / 'library.json'
        self.record = {'title': 'One', 'file': 'one.ogg', 'approved': True, 'tags': {'calm': .8}}

    def write(self, records):
        self.manifest.write_text(json.dumps(records), encoding='utf-8')

    def test_import_update_and_approved_filter(self):
        self.write([self.record])
        self.assertEqual(import_manifest(self.manifest, self.database, self.audio), 1)
        tracks = MusicLibrary(self.database).tracks()
        self.assertEqual(len(tracks), 1)
        track = tracks[0]
        self.assertEqual(track.tags, {'calm': .8})
        self.assertEqual(track.file_path, 'one.ogg')
        self.record.update(title='Updated', approved=False, tags={'warm': .5})
        self.write([self.record])
        import_manifest(self.manifest, self.database, self.audio)
        self.assertEqual(MusicLibrary(self.database).tracks(), [])
        updated = MusicLibrary(self.database).tracks(approved_only=False)
        self.assertEqual(len(updated), 1)
        self.assertEqual(updated[0].track_id, track.track_id)
        self.assertEqual(updated[0].tags, {'warm': .5})

    def test_bad_manifest_changes_no_existing_library(self):
        self.write([self.record])
        import_manifest(self.manifest, self.database, self.audio)
        self.write([dict(self.record, title='Should not save'), {'title': 'Missing', 'file': 'missing.ogg'}])
        with self.assertRaises(ValueError):
            import_manifest(self.manifest, self.database, self.audio)
        self.assertEqual(MusicLibrary(self.database).tracks()[0].title, 'One')

    def test_rejects_invalid_tags_and_approval(self):
        for changes in [{'tags': {'calm': 1.1}}, {'tags': {'calm': True}},
                        {'tags': {'calm': float('nan')}}, {'approved': 'yes'},
                        {'tags': []}, {'title': ''}, {'tags': {' calm': .2}}]:
            with self.subTest(changes=changes):
                self.write([dict(self.record, **changes)])
                with self.assertRaises(ValueError):
                    read_manifest(self.manifest, self.audio)

    def test_rejects_outside_file_and_duplicate(self):
        (self.root / 'outside.ogg').write_bytes(b'placeholder')
        for records in [[dict(self.record, file='../outside.ogg')],
                        [self.record, self.record],
                        [dict(self.record, file=str(self.audio / 'one.ogg'))]]:
            self.write(records)
            with self.assertRaises(ValueError):
                read_manifest(self.manifest, self.audio)

    def test_foreign_keys_and_intensity_constraints(self):
        initialize_database(self.database)
        with closing(connect(self.database)) as c:
            for sql in ["INSERT INTO track_tag VALUES (999, 'calm', .5)",
                        "INSERT INTO music_request (order_id, track_id) VALUES (999, 999)"]:
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute(sql)
                c.rollback()
            c.execute("INSERT INTO track (title, file_path) VALUES ('A', 'a.ogg')")
            track_id = c.execute('SELECT track_id FROM track').fetchone()[0]
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute('INSERT INTO track_tag VALUES (?, ?, ?)', (track_id, 'calm', 2))
            c.rollback()

    def test_available_tracks_excludes_missing_files(self):
        self.write([self.record])
        import_manifest(self.manifest, self.database, self.audio)
        self.assertEqual(len(MusicLibrary(self.database).available_tracks(self.audio)), 1)
        (self.audio / 'one.ogg').unlink()
        self.assertEqual(MusicLibrary(self.database).available_tracks(self.audio), [])


if __name__ == '__main__':
    unittest.main()
