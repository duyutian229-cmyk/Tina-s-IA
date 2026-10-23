class Order:
    """One order record in the current prototype (drink is still stored as text)."""

    def __init__(self, order_id, drink, nickname, created_at):
        self.order_id = order_id
        self.drink = drink
        self.nickname = nickname
        self.created_at = created_at

    @classmethod
    def from_row(cls, row):
        """Convert a SQLite row into an independent Order object."""
        return cls(row["id"], row["drink"], row["nickname"], row["created_at"])

    def to_dict(self):
        """Return the order fields currently displayed by the customer page."""
        return {
            "order_id": self.order_id,
            "drink": self.drink,
            "nickname": self.nickname,
        }
