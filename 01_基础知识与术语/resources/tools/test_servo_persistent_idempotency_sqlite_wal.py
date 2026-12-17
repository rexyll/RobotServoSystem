"""Crash-recovery tests for a SQLite/WAL idempotency ledger.

This is an isolated knowledge-base prototype, not production servo code.
Run: python -m unittest -v test_servo_persistent_idempotency_sqlite_wal.py
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def connect(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=5.0, isolation_level=None)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA busy_timeout=5000")
    return db


def initialize(path: str) -> None:
    with connect(path) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS operations (
                namespace TEXT NOT NULL,
                idempotency_key TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                state TEXT NOT NULL CHECK (state IN ('completed')),
                result_json TEXT NOT NULL,
                PRIMARY KEY (namespace, idempotency_key)
            );
            CREATE TABLE IF NOT EXISTS effects (
                namespace TEXT NOT NULL,
                idempotency_key TEXT NOT NULL,
                effect_value TEXT NOT NULL,
                PRIMARY KEY (namespace, idempotency_key)
            );
        """)


class IdempotencyConflict(RuntimeError):
    pass


def execute_once(path: str, namespace: str, key: str,
                 payload_hash: str, effect_value: str) -> dict:
    """Atomically persist the operation result and a database-local effect."""
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT payload_hash, result_json FROM operations "
            "WHERE namespace=? AND idempotency_key=?",
            (namespace, key),
        ).fetchone()
        if row is not None:
            if row[0] != payload_hash:
                db.execute("ROLLBACK")
                raise IdempotencyConflict("key already used with another payload")
            db.execute("COMMIT")
            return json.loads(row[1])

        result = {"accepted": True, "key": key, "effect": effect_value}
        db.execute(
            "INSERT INTO effects(namespace,idempotency_key,effect_value) "
            "VALUES(?,?,?)", (namespace, key, effect_value)
        )
        db.execute(
            "INSERT INTO operations(namespace,idempotency_key,payload_hash,state,result_json) "
            "VALUES(?,?,?,'completed',?)",
            (namespace, key, payload_hash,
             json.dumps(result, sort_keys=True)),
        )
        db.execute("COMMIT")
        return result


def crash_worker(path: str, phase: str) -> None:
    """Subprocess entry: terminate without Python cleanup at a chosen boundary."""
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "INSERT INTO effects VALUES('crash-test','key-1','one-effect')"
        )
        db.execute(
            "INSERT INTO operations VALUES('crash-test','key-1','hash-1',"
            "'completed','{\"ok\":true}')"
        )
        if phase == "before-commit":
            os._exit(31)
        db.execute("COMMIT")
        if phase == "after-commit":
            os._exit(32)
    raise AssertionError("worker should have terminated with os._exit")


class SQLiteWalCrashRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp.name) / "ledger.sqlite3")
        initialize(self.db_path)

    def tearDown(self):
        self.temp.cleanup()

    def rows(self, table: str) -> int:
        with connect(self.db_path) as db:
            return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    def test_same_key_and_same_payload_replays_result_without_second_effect(self):
        first = execute_once(self.db_path, "robot-A", "cmd-0001", "sha256:a", "move-1")
        second = execute_once(self.db_path, "robot-A", "cmd-0001", "sha256:a", "move-1")
        self.assertEqual(first, second)
        self.assertEqual(self.rows("operations"), 1)
        self.assertEqual(self.rows("effects"), 1)

    def test_same_key_with_different_payload_fails_closed(self):
        execute_once(self.db_path, "robot-A", "cmd-0001", "sha256:a", "move-1")
        with self.assertRaises(IdempotencyConflict):
            execute_once(self.db_path, "robot-A", "cmd-0001", "sha256:b", "move-2")
        self.assertEqual(self.rows("effects"), 1)

    def run_crash_worker(self, phase: str, expected_code: int):
        proc = subprocess.run(
            [sys.executable, __file__, "--crash-worker", self.db_path, phase],
            check=False, timeout=10,
        )
        self.assertEqual(proc.returncode, expected_code)

    def test_crash_before_commit_rolls_back_ledger_and_database_effect(self):
        self.run_crash_worker("before-commit", 31)
        self.assertEqual(self.rows("operations"), 0)
        self.assertEqual(self.rows("effects"), 0)

    def test_crash_after_commit_before_response_replays_durable_result(self):
        self.run_crash_worker("after-commit", 32)
        self.assertEqual(self.rows("operations"), 1)
        self.assertEqual(self.rows("effects"), 1)
        result = execute_once(
            self.db_path, "crash-test", "key-1", "hash-1", "must-not-repeat"
        )
        self.assertEqual(result, {"ok": True})
        self.assertEqual(self.rows("effects"), 1)

    def test_namespace_isolation_prevents_cross_robot_key_collision(self):
        execute_once(self.db_path, "robot-A", "cmd-1", "hash", "A")
        execute_once(self.db_path, "robot-B", "cmd-1", "hash", "B")
        self.assertEqual(self.rows("operations"), 2)
        self.assertEqual(self.rows("effects"), 2)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--crash-worker":
        crash_worker(sys.argv[2], sys.argv[3])
    else:
        unittest.main(verbosity=2)
