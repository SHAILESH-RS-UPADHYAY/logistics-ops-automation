"""Where finished bookings go. `FakeTms` is a table in the demo database; a client for SLIC's real
TMS API takes its place by offering the same four calls.
"""

import json
import sqlite3
from typing import Protocol


class TmsClient(Protocol):
    def post(self, booking_id: int, payload: dict[str, object]) -> None: ...
    def update(self, booking_id: int, payload: dict[str, object], status: str) -> None: ...
    def set_status(self, booking_id: int, status: str) -> None: ...
    def delete(self, booking_id: int) -> None: ...


class FakeTms:
    """The stand-in TMS: one row per booking, written in the caller's transaction."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def post(self, booking_id: int, payload: dict[str, object]) -> None:
        self.conn.execute(
            "insert into tms_bookings values (?, ?, 'pending')",
            (booking_id, json.dumps(payload, default=str)),
        )

    def update(self, booking_id: int, payload: dict[str, object], status: str) -> None:
        self.conn.execute(
            "update tms_bookings set payload = ?, status = ? where booking_id = ?",
            (json.dumps(payload, default=str), status, booking_id),
        )

    def set_status(self, booking_id: int, status: str) -> None:
        self.conn.execute(
            "update tms_bookings set status = ? where booking_id = ?", (status, booking_id)
        )

    def delete(self, booking_id: int) -> None:
        self.conn.execute("delete from tms_bookings where booking_id = ?", (booking_id,))
