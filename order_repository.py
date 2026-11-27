from contextlib import closing
import json
from database import connect
from models import Order


ORDER_QUERY = """SELECT orders.*, music_request.track_id AS selected_track_id,
    music_request.status AS request_status, track.title AS track_title,
    track.artist AS track_artist
    FROM orders LEFT JOIN music_request ON music_request.order_id = orders.id
    LEFT JOIN track ON track.track_id = music_request.track_id WHERE orders.id = ?"""


class SubmissionConflict(ValueError):
    """A retry key must always describe the same customer input."""


class OrderRepository:
    """Store orders and convert retrieved database rows into Order objects."""

    def __init__(self, database_path):
        self.database_path = database_path

    def menu(self):
        with closing(connect(self.database_path)) as connection:
            return [dict(row) for row in connection.execute(
                'SELECT drink_id, code, name FROM drink ORDER BY drink_id'
            )]

    def create(self, drink, nickname, ambience=None, recommended_track_id=None,
               submission_key=None, recommendation_details=None):
        with closing(connect(self.database_path)) as connection, connection:
            connection.execute('BEGIN IMMEDIATE')
            if submission_key is not None:
                existing = connection.execute('SELECT * FROM orders WHERE submission_key=?', (submission_key,)).fetchone()
                if existing is not None:
                    if (existing['drink'], existing['nickname'], existing['ambience']) != (drink, nickname, ambience):
                        raise SubmissionConflict('This submission key already belongs to different order details.')
                    return Order.from_row(connection.execute(ORDER_QUERY, (existing['id'],)).fetchone())
            selected = connection.execute('SELECT drink_id FROM drink WHERE code = ?', (drink,)).fetchone()
            if selected is None:
                raise ValueError('Please select a drink from the menu.')
            cursor = connection.execute(
                '''INSERT INTO orders (drink, drink_id, nickname, ambience, submission_key,
                    recommendation_details) VALUES (?, ?, ?, ?, ?, ?)''',
                (drink, selected['drink_id'], nickname, ambience, submission_key,
                 json.dumps(recommendation_details, ensure_ascii=False) if recommendation_details else None),
            )
            if recommended_track_id is not None:
                track = connection.execute('SELECT is_approved FROM track WHERE track_id = ?',
                                           (recommended_track_id,)).fetchone()
                if track is None or not track['is_approved']:
                    raise ValueError('The selected track is not in the approved collection.')
                connection.execute('INSERT INTO music_request (order_id, track_id) VALUES (?, ?)',
                                   (cursor.lastrowid, recommended_track_id))
            row = connection.execute(ORDER_QUERY, (cursor.lastrowid,)).fetchone()
            return Order.from_row(row)

    def get(self, order_id):
        with closing(connect(self.database_path)) as connection:
            row = connection.execute(ORDER_QUERY, (order_id,)).fetchone()
        return Order.from_row(row) if row is not None else None
