"""Transactional outbox, idempotent inbox and device-ack uncertainty model.

Isolated knowledge-base prototype. No real broker, fieldbus or servo is controlled.
Run: python -m unittest -v test_servo_transactional_outbox_device_ack.py
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
import tempfile
import unittest
import uuid
from pathlib import Path


@contextmanager
def db_connect(path: str):
    db = sqlite3.connect(path, isolation_level=None, timeout=5)
    try:
        db.execute("PRAGMA busy_timeout=5000")
        yield db
    finally:
        db.close()


def init_source(path: str) -> None:
    with db_connect(path) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS commands(
            command_id TEXT PRIMARY KEY,
            aggregate_id TEXT NOT NULL,
            sequence_no INTEGER NOT NULL,
            payload_json TEXT NOT NULL,
            state TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS outbox(
            event_id TEXT PRIMARY KEY,
            aggregate_id TEXT NOT NULL,
            sequence_no INTEGER NOT NULL,
            payload_json TEXT NOT NULL,
            state TEXT NOT NULL CHECK(state IN ('PENDING','LEASED','SENT')),
            lease_token TEXT,
            lease_until INTEGER NOT NULL DEFAULT 0,
            attempts INTEGER NOT NULL DEFAULT 0,
            UNIQUE(aggregate_id, sequence_no)
        );
        CREATE INDEX IF NOT EXISTS outbox_ready
            ON outbox(state, lease_until, aggregate_id, sequence_no);
        """)


def init_broker(path: str) -> None:
    with db_connect(path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS messages(
            delivery_id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL,
            payload_json TEXT NOT NULL
        )""")


def init_consumer(path: str) -> None:
    with db_connect(path) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS inbox(
            event_id TEXT PRIMARY KEY,
            processed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS effects(
            event_id TEXT PRIMARY KEY,
            effect_json TEXT NOT NULL
        );
        """)


def create_command(source: str, aggregate: str, seq: int,
                   command_id: str, payload: dict) -> str:
    event_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{aggregate}:{seq}:{command_id}"))
    encoded = json.dumps(payload, sort_keys=True)
    with db_connect(source) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT INTO commands VALUES(?,?,?,?, 'PENDING')",
                   (command_id, aggregate, seq, encoded))
        db.execute("INSERT INTO outbox VALUES(?,?,?,?, 'PENDING', NULL, 0, 0)",
                   (event_id, aggregate, seq, encoded))
        db.execute("COMMIT")
    return event_id


def relay_publish(source: str, broker: str, event_id: str,
                  now: int, lease_seconds: int = 30,
                  crash_after_publish: bool = False) -> bool:
    """Claim one event, publish, then mark SENT; broker publication is separate."""
    token = str(uuid.uuid4())
    with db_connect(source) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT payload_json FROM outbox WHERE event_id=? AND "
            "(state='PENDING' OR (state='LEASED' AND lease_until<=?))",
            (event_id, now),
        ).fetchone()
        if row is None:
            db.execute("ROLLBACK")
            return False
        payload = row[0]
        db.execute(
            "UPDATE outbox SET state='LEASED',lease_token=?,lease_until=?,"
            "attempts=attempts+1 WHERE event_id=?",
            (token, now + lease_seconds, event_id),
        )
        db.execute("COMMIT")

    with db_connect(broker) as broker_db:
        broker_db.execute("INSERT INTO messages(event_id,payload_json) VALUES(?,?)",
                          (event_id, payload))

    if crash_after_publish:
        # Simulates process loss after external publish but before outbox SENT update.
        return False

    with db_connect(source) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "UPDATE outbox SET state='SENT',lease_token=NULL,lease_until=0 "
            "WHERE event_id=? AND state='LEASED' AND lease_token=?",
            (event_id, token),
        )
        changed = db.execute("SELECT changes()").fetchone()[0]
        db.execute("COMMIT")
        return changed == 1


def consume_once(consumer: str, event_id: str, payload: dict) -> bool:
    """Inbox insert and consumer-local DB effect share one transaction."""
    encoded = json.dumps(payload, sort_keys=True)
    with db_connect(consumer) as db:
        db.execute("BEGIN IMMEDIATE")
        cur = db.execute("INSERT OR IGNORE INTO inbox(event_id) VALUES(?)", (event_id,))
        if cur.rowcount == 0:
            db.execute("COMMIT")
            return False
        db.execute("INSERT INTO effects(event_id,effect_json) VALUES(?,?)",
                   (event_id, encoded))
        db.execute("COMMIT")
        return True


DEVICE_TRANSITIONS = {
    "PENDING": {"SENT"},
    "SENT": {"ACKNOWLEDGED", "UNKNOWN"},
    "UNKNOWN": {"RECONCILIATION_REQUIRED"},
    "RECONCILIATION_REQUIRED": {"RECONCILED_EXECUTED", "RECONCILED_NOT_EXECUTED"},
    "RECONCILED_NOT_EXECUTED": {"RETRY_AUTHORIZED"},
    "RETRY_AUTHORIZED": {"SENT"},
    "ACKNOWLEDGED": set(),
    "RECONCILED_EXECUTED": set(),
}


def transition_device_state(current: str, target: str) -> str:
    if target not in DEVICE_TRANSITIONS.get(current, set()):
        raise ValueError(f"illegal device command transition: {current} -> {target}")
    return target


class TransactionalOutboxTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.source = str(root / "source.sqlite")
        self.broker = str(root / "broker.sqlite")
        self.consumer = str(root / "consumer.sqlite")
        init_source(self.source)
        init_broker(self.broker)
        init_consumer(self.consumer)

    def tearDown(self):
        self.tmp.cleanup()

    def count(self, path: str, table: str) -> int:
        with db_connect(path) as db:
            return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    def test_command_and_outbox_event_commit_atomically(self):
        event = create_command(self.source, "axis-1", 1, "cmd-1", {"target": 1200})
        self.assertEqual(self.count(self.source, "commands"), 1)
        self.assertEqual(self.count(self.source, "outbox"), 1)
        with db_connect(self.source) as db:
            row = db.execute("SELECT event_id,state FROM outbox").fetchone()
        self.assertEqual(row, (event, "PENDING"))

    def test_publish_then_crash_causes_duplicate_delivery_but_stable_event_id(self):
        event = create_command(self.source, "axis-1", 1, "cmd-1", {"target": 1200})
        self.assertFalse(relay_publish(self.source, self.broker, event, now=100,
                                       crash_after_publish=True))
        self.assertEqual(self.count(self.broker, "messages"), 1)
        # Lease expires; relay republishes the same immutable event identity.
        self.assertTrue(relay_publish(self.source, self.broker, event, now=131))
        self.assertEqual(self.count(self.broker, "messages"), 2)
        with db_connect(self.broker) as db:
            ids = [r[0] for r in db.execute("SELECT event_id FROM messages")]
        self.assertEqual(ids, [event, event])

    def test_consumer_inbox_deduplicates_redelivery_atomically_with_effect(self):
        event = create_command(self.source, "axis-1", 1, "cmd-1", {"target": 1200})
        self.assertTrue(consume_once(self.consumer, event, {"target": 1200}))
        self.assertFalse(consume_once(self.consumer, event, {"target": 1200}))
        self.assertEqual(self.count(self.consumer, "inbox"), 1)
        self.assertEqual(self.count(self.consumer, "effects"), 1)

    def test_unknown_device_ack_requires_reconciliation_before_retry(self):
        state = transition_device_state("PENDING", "SENT")
        state = transition_device_state(state, "UNKNOWN")
        state = transition_device_state(state, "RECONCILIATION_REQUIRED")
        with self.assertRaises(ValueError):
            transition_device_state(state, "SENT")
        state = transition_device_state(state, "RECONCILED_NOT_EXECUTED")
        state = transition_device_state(state, "RETRY_AUTHORIZED")
        self.assertEqual(transition_device_state(state, "SENT"), "SENT")

    def test_acknowledged_command_is_terminal_in_this_model(self):
        state = transition_device_state("PENDING", "SENT")
        state = transition_device_state(state, "ACKNOWLEDGED")
        with self.assertRaises(ValueError):
            transition_device_state(state, "SENT")


if __name__ == "__main__":
    unittest.main(verbosity=2)
