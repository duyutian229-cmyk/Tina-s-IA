import json


class Order:
    """One saved order; legacy drink text is retained during the schema transition."""

    def __init__(self, order_id, drink, nickname, created_at, ambience=None, drink_id=None, recommendation=None):
        self.order_id = order_id
        self.drink = drink
        self.nickname = nickname
        self.created_at = created_at
        self.ambience = ambience
        self.drink_id = drink_id
        self.recommendation = recommendation

    @classmethod
    def from_row(cls, row):
        recommendation = None
        if 'selected_track_id' in row.keys() and row['selected_track_id'] is not None:
            recommendation = {
                'track_id': row['selected_track_id'], 'title': row['track_title'],
                'artist': row['track_artist'], 'status': row['request_status'],
            }
            if 'recommendation_details' in row.keys() and row['recommendation_details']:
                recommendation['explanation'] = json.loads(row['recommendation_details'])
        return cls(row['id'], row['drink'], row['nickname'], row['created_at'],
                   row['ambience'], row['drink_id'], recommendation)

    def to_dict(self):
        return {
            'order_id': self.order_id,
            'drink': self.drink,
            'nickname': self.nickname,
            'created_at': self.created_at,
            'ambience': self.ambience,
            'drink_id': self.drink_id,
            'recommendation': self.recommendation,
        }


class Track:
    """A library record with metadata, not an already selected recommendation."""

    def __init__(self, track_id, title, artist, file_path, is_approved, tags):
        self.track_id = track_id
        self.title = title
        self.artist = artist
        self.file_path = file_path
        self.is_approved = bool(is_approved)
        self.tags = tags
