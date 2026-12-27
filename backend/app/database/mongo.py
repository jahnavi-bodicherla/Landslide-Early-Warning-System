"""Optional MongoDB persistence.

The rule for this prototype: MongoDB is a bonus, never a dependency. If the URI
is empty, pymongo is missing, or the server does not answer inside the timeout,
the app logs one line and keeps running on the in-memory store.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import settings

log = logging.getLogger("landslide.mongo")


class MongoGateway:
    def __init__(self) -> None:
        self.client = None
        self.db = None
        self.status = "DISABLED"
        self.detail = "MONGODB_URI not set - running on the in-memory store"

    def connect(self) -> None:
        if not settings.mongodb_uri:
            log.info("MongoDB not configured. Using in-memory store.")
            return
        try:
            from pymongo import MongoClient  # imported lazily: optional dependency

            self.client = MongoClient(
                settings.mongodb_uri,
                serverSelectionTimeoutMS=settings.mongo_timeout_ms,
                connectTimeoutMS=settings.mongo_timeout_ms,
            )
            self.client.admin.command("ping")
            self.db = self.client[settings.database_name]
            self.status = "CONNECTED"
            self.detail = f"Connected to {settings.database_name}"
            log.info("MongoDB connected: %s", settings.database_name)
        except ModuleNotFoundError:
            self.status = "UNAVAILABLE"
            self.detail = "pymongo is not installed - running on the in-memory store"
            log.warning(self.detail)
        except Exception as exc:  # noqa: BLE001
            self.client = None
            self.db = None
            self.status = "UNAVAILABLE"
            self.detail = f"MongoDB unreachable ({type(exc).__name__}) - running on the in-memory store"
            log.warning(self.detail)

    @property
    def connected(self) -> bool:
        return self.db is not None

    # ---- writes are best-effort: a failure must never break a request ------
    def upsert_many(self, collection: str, docs: list[dict[str, Any]], key: str = "id") -> None:
        if not self.connected:
            return
        try:
            from pymongo import ReplaceOne

            ops = [ReplaceOne({key: d[key]}, d, upsert=True) for d in docs if key in d]
            if ops:
                self.db[collection].bulk_write(ops, ordered=False)
        except Exception as exc:  # noqa: BLE001
            log.warning("Mongo write to %s skipped: %s", collection, exc)

    def insert(self, collection: str, doc: dict[str, Any]) -> None:
        if not self.connected:
            return
        try:
            self.db[collection].insert_one(dict(doc))
        except Exception as exc:  # noqa: BLE001
            log.warning("Mongo insert to %s skipped: %s", collection, exc)

    def close(self) -> None:
        if self.client is not None:
            try:
                self.client.close()
            except Exception:  # noqa: BLE001
                pass


mongo = MongoGateway()
