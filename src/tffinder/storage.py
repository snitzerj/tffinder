from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Iterable, List, Optional

from .models import Listing


class ListingStore:
    def __init__(self, db_path: str | Path = "data/tffinder.db"):
        self.path = Path(db_path)
        if self.path.parent and not self.path.parent.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        with self.conn:
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS searches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT UNIQUE,
                    fetched_at INTEGER
                )
                """
            )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS listings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query_id INTEGER,
                    retailer TEXT,
                    title TEXT,
                    price REAL,
                    currency TEXT,
                    url TEXT,
                    rating REAL,
                    reviews_count INTEGER,
                    raw_price TEXT,
                    metadata TEXT,
                    FOREIGN KEY(query_id) REFERENCES searches(id) ON DELETE CASCADE
                )
                """
            )

    def save(self, query: str, listings: Iterable[Listing]) -> None:
        timestamp = int(time.time())
        with self.conn:
            self.conn.execute(
                "INSERT INTO searches(query, fetched_at) VALUES (?, ?) "
                "ON CONFLICT(query) DO UPDATE SET fetched_at=excluded.fetched_at",
                (query, timestamp),
            )
            row = self.conn.execute("SELECT id FROM searches WHERE query=?", (query,)).fetchone()
            if not row:
                return
            query_id = row["id"]
            self.conn.execute("DELETE FROM listings WHERE query_id=?", (query_id,))
            payload = [
                (
                    query_id,
                    listing.retailer,
                    listing.title,
                    listing.price,
                    listing.currency,
                    listing.url,
                    listing.rating,
                    listing.reviews_count,
                    listing.raw_price,
                    json.dumps(listing.metadata or {}),
                )
                for listing in listings
            ]
            self.conn.executemany(
                """
                INSERT INTO listings (
                    query_id, retailer, title, price, currency, url, rating,
                    reviews_count, raw_price, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                payload,
            )

    def load(self, query: str, max_age_minutes: int) -> Optional[List[Listing]]:
        row = self.conn.execute("SELECT id, fetched_at FROM searches WHERE query=?", (query,)).fetchone()
        if not row:
            return None
        age_seconds = time.time() - row["fetched_at"]
        if age_seconds > max_age_minutes * 60:
            return None
        query_id = row["id"]
        rows = self.conn.execute(
            "SELECT retailer, title, price, currency, url, rating, reviews_count, raw_price, metadata "
            "FROM listings WHERE query_id=?",
            (query_id,),
        ).fetchall()
        listings = []
        for result in rows:
            metadata = json.loads(result["metadata"] or "{}")
            listings.append(
                Listing(
                    retailer=result["retailer"],
                    title=result["title"],
                    price=result["price"],
                    currency=result["currency"],
                    url=result["url"],
                    rating=result["rating"],
                    reviews_count=result["reviews_count"],
                    raw_price=result["raw_price"],
                    metadata=metadata,
                )
            )
        return listings

    def close(self) -> None:
        self.conn.close()
