from contextlib import closing
import sqlite3

from models import Order


class OrderRepository:
    """Keep SQL separate from the HTTP route and the Order data object."""

    def __init__(self, database_path):
        self.database_path = database_path

    def create(self, drink, nickname):
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            connection.row_factory = sqlite3.Row
            cursor = connection.execute(
                "INSERT INTO orders (drink, nickname) VALUES (?, ?)",
                (drink, nickname),
            )
            row = connection.execute(
                "SELECT id, drink, nickname, created_at FROM orders WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
            order = Order.from_row(row)
        return order

    def get(self, order_id):
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                "SELECT id, drink, nickname, created_at FROM orders WHERE id = ?",
                (order_id,),
            ).fetchone()
        return Order.from_row(row) if row is not None else None
