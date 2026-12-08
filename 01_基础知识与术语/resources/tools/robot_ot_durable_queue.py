#!/usr/bin/env python3
"""SQLite/WAL durable queue model for synthetic robot OT failure-injection tests."""
from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path


class QueuePayloadConflict(ValueError):
    """An event ID was reused with a different payload."""


class QueueLeaseLost(RuntimeError):
    """A stale or invalid lease attempted to acknowledge a queue event."""


def canonical_payload(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


class SQLiteDurableQueue:
    """Local single-host queue demonstration; not a distributed broker."""

    SCHEMA_VERSION = "1"

    def __init__(self, database_path, busy_timeout_ms=5000):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(
            str(self.database_path), timeout=busy_timeout_ms / 1000,
            isolation_level=None,
        )
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA busy_timeout = %d" % int(busy_timeout_ms))
        self.connection.execute("PRAGMA foreign_keys = ON")
        row = self.connection.execute("PRAGMA journal_mode = WAL").fetchone()
        self.journal_mode = str(row[0]).lower() if row else "unknown"
        self.connection.execute("PRAGMA synchronous = FULL")
        self.synchronous = int(self.connection.execute("PRAGMA synchronous").fetchone()[0])
        if self.journal_mode != "wal":
            self.close()
            raise RuntimeError("SQLite refused WAL mode; got " + self.journal_mode)
        if self.synchronous != 2:
            self.close()
            raise RuntimeError("SQLite synchronous FULL was not applied")
        self._initialize_schema()

    def _initialize_schema(self):
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS queue_metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS queue_events (
                event_id TEXT PRIMARY KEY,
                payload_json TEXT NOT NULL,
                enqueued_at REAL NOT NULL,
                state TEXT NOT NULL CHECK (state IN ('pending', 'leased', 'acked')),
                attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
                lease_owner TEXT,
                lease_token TEXT,
                lease_until REAL,
                acked_at REAL,
                last_error TEXT,
                CHECK (
                    (state = 'pending' AND lease_owner IS NULL AND lease_token IS NULL AND lease_until IS NULL)
                    OR
                    (state = 'leased' AND lease_owner IS NOT NULL AND lease_token IS NOT NULL AND lease_until IS NOT NULL)
                    OR
                    (state = 'acked' AND lease_owner IS NULL AND lease_token IS NULL AND lease_until IS NULL AND acked_at IS NOT NULL)
                )
            );
            CREATE INDEX IF NOT EXISTS idx_queue_events_ready
                ON queue_events(state, enqueued_at, event_id);
            CREATE INDEX IF NOT EXISTS idx_queue_events_lease
                ON queue_events(state, lease_until);
            CREATE TABLE IF NOT EXISTS simulated_sink_receipts (
                event_id TEXT PRIMARY KEY,
                payload_json TEXT NOT NULL,
                first_received_at REAL NOT NULL
            );
        """)
        existing = self.connection.execute(
            "SELECT value FROM queue_metadata WHERE key = 'schema_version'"
        ).fetchone()
        if existing and existing["value"] != self.SCHEMA_VERSION:
            raise RuntimeError("unsupported queue schema version: " + existing["value"])
        self.connection.execute(
            "INSERT OR IGNORE INTO queue_metadata(key, value) VALUES('schema_version', ?)",
            (self.SCHEMA_VERSION,),
        )

    def _begin(self):
        self.connection.execute("BEGIN IMMEDIATE")

    def enqueue(self, event_id, payload, now=None):
        if not isinstance(event_id, str) or not event_id.strip():
            raise ValueError("event_id must be a non-empty string")
        payload_json = canonical_payload(payload)
        timestamp = time.time() if now is None else float(now)
        self._begin()
        try:
            existing = self.connection.execute(
                "SELECT payload_json FROM queue_events WHERE event_id = ?", (event_id,)
            ).fetchone()
            if existing:
                if existing["payload_json"] != payload_json:
                    raise QueuePayloadConflict("event_id already exists with a different payload")
                self.connection.execute("COMMIT")
                return False
            self.connection.execute(
                """INSERT INTO queue_events
                   (event_id, payload_json, enqueued_at, state, attempts)
                   VALUES (?, ?, ?, 'pending', 0)""",
                (event_id, payload_json, timestamp),
            )
            self.connection.execute("COMMIT")
            return True
        except Exception:
            if self.connection.in_transaction:
                self.connection.execute("ROLLBACK")
            raise

    def enqueue_uncommitted_for_crash_test(self, event_id, payload, now=None):
        """Test-only failpoint helper; caller must terminate before commit."""
        payload_json = canonical_payload(payload)
        timestamp = time.time() if now is None else float(now)
        self._begin()
        self.connection.execute(
            """INSERT INTO queue_events
               (event_id, payload_json, enqueued_at, state, attempts)
               VALUES (?, ?, ?, 'pending', 0)""",
            (event_id, payload_json, timestamp),
        )

    def recover_expired_leases(self, now=None):
        timestamp = time.time() if now is None else float(now)
        self._begin()
        try:
            cursor = self.connection.execute(
                """UPDATE queue_events
                   SET state='pending', lease_owner=NULL, lease_token=NULL, lease_until=NULL,
                       last_error=COALESCE(last_error, 'lease_expired')
                   WHERE state='leased' AND lease_until <= ?""",
                (timestamp,),
            )
            recovered = cursor.rowcount
            self.connection.execute("COMMIT")
            return recovered
        except Exception:
            if self.connection.in_transaction:
                self.connection.execute("ROLLBACK")
            raise

    def claim_next(self, worker_id, lease_seconds=30.0, now=None):
        if not isinstance(worker_id, str) or not worker_id.strip():
            raise ValueError("worker_id must be a non-empty string")
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, (int, float)) or lease_seconds <= 0:
            raise ValueError("lease_seconds must be > 0")
        timestamp = time.time() if now is None else float(now)
        self._begin()
        try:
            self.connection.execute(
                """UPDATE queue_events
                   SET state='pending', lease_owner=NULL, lease_token=NULL, lease_until=NULL,
                       last_error=COALESCE(last_error, 'lease_expired')
                   WHERE state='leased' AND lease_until <= ?""",
                (timestamp,),
            )
            row = self.connection.execute(
                """SELECT event_id, payload_json, attempts
                   FROM queue_events WHERE state='pending'
                   ORDER BY enqueued_at, event_id LIMIT 1"""
            ).fetchone()
            if row is None:
                self.connection.execute("COMMIT")
                return None
            lease_token = uuid.uuid4().hex
            lease_until = timestamp + float(lease_seconds)
            self.connection.execute(
                """UPDATE queue_events
                   SET state='leased', attempts=attempts+1, lease_owner=?, lease_token=?, lease_until=?
                   WHERE event_id=? AND state='pending'""",
                (worker_id, lease_token, lease_until, row["event_id"]),
            )
            self.connection.execute("COMMIT")
            return {
                "event_id": row["event_id"],
                "payload": json.loads(row["payload_json"]),
                "payload_json": row["payload_json"],
                "attempts": row["attempts"] + 1,
                "lease_owner": worker_id,
                "lease_token": lease_token,
                "lease_until": lease_until,
            }
        except Exception:
            if self.connection.in_transaction:
                self.connection.execute("ROLLBACK")
            raise

    def record_sink_effect(self, event_id, payload, now=None):
        """Model a downstream idempotency key with a unique event_id."""
        payload_json = canonical_payload(payload)
        timestamp = time.time() if now is None else float(now)
        self._begin()
        try:
            existing = self.connection.execute(
                "SELECT payload_json FROM simulated_sink_receipts WHERE event_id=?", (event_id,)
            ).fetchone()
            if existing:
                if existing["payload_json"] != payload_json:
                    raise QueuePayloadConflict("sink idempotency key reused with a different payload")
                self.connection.execute("COMMIT")
                return False
            self.connection.execute(
                """INSERT INTO simulated_sink_receipts(event_id, payload_json, first_received_at)
                   VALUES (?, ?, ?)""",
                (event_id, payload_json, timestamp),
            )
            self.connection.execute("COMMIT")
            return True
        except Exception:
            if self.connection.in_transaction:
                self.connection.execute("ROLLBACK")
            raise

    def acknowledge(self, event_id, lease_token, now=None):
        timestamp = time.time() if now is None else float(now)
        self._begin()
        try:
            row = self.connection.execute(
                "SELECT state, lease_token, lease_until FROM queue_events WHERE event_id=?", (event_id,)
            ).fetchone()
            if row is None:
                raise QueueLeaseLost("queue event does not exist")
            if row["state"] == "acked":
                self.connection.execute("COMMIT")
                return False
            if (row["state"] != "leased" or row["lease_token"] != lease_token
                    or row["lease_until"] is None or row["lease_until"] <= timestamp):
                raise QueueLeaseLost("lease is stale, expired, or no longer owned by this worker")
            self.connection.execute(
                """UPDATE queue_events
                   SET state='acked', lease_owner=NULL, lease_token=NULL, lease_until=NULL, acked_at=?
                   WHERE event_id=?""",
                (timestamp, event_id),
            )
            self.connection.execute("COMMIT")
            return True
        except Exception:
            if self.connection.in_transaction:
                self.connection.execute("ROLLBACK")
            raise

    def get_event(self, event_id):
        row = self.connection.execute(
            "SELECT * FROM queue_events WHERE event_id=?", (event_id,)
        ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["payload"] = json.loads(result["payload_json"])
        return result

    def counts(self):
        result = {"pending": 0, "leased": 0, "acked": 0, "sink_receipts": 0, "total": 0}
        for row in self.connection.execute(
            "SELECT state, COUNT(*) AS count FROM queue_events GROUP BY state"
        ):
            result[row["state"]] = row["count"]
            result["total"] += row["count"]
        result["sink_receipts"] = self.connection.execute(
            "SELECT COUNT(*) FROM simulated_sink_receipts"
        ).fetchone()[0]
        return result

    def integrity_check(self):
        rows = [row[0] for row in self.connection.execute("PRAGMA integrity_check")]
        return {"ok": rows == ["ok"], "messages": rows}

    def close(self):
        connection = getattr(self, "connection", None)
        if connection is not None:
            connection.close()
            self.connection = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
