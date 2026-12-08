#!/usr/bin/env python3
"""Inject abrupt process exits around SQLite/WAL queue commit and delivery boundaries."""
from __future__ import annotations

import argparse
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from robot_ot_durable_queue import SQLiteDurableQueue


CRASH_CODES = {
    "before-enqueue-commit": 74,
    "after-claim": 71,
    "after-sink-before-ack": 72,
    "after-ack": 73,
}


def _worker(database, owner, lease_seconds, crash_at, event_id=None, payload_json=None):
    with SQLiteDurableQueue(database) as queue:
        if crash_at == "before-enqueue-commit":
            if not event_id or payload_json is None:
                raise ValueError("before-enqueue-commit requires --event-id and --payload-json")
            queue.enqueue_uncommitted_for_crash_test(
                event_id, json.loads(payload_json))
            os._exit(CRASH_CODES[crash_at])

        claimed = queue.claim_next(owner, lease_seconds=lease_seconds)
        if claimed is None:
            print(json.dumps({"claimed": False, "worker": owner}, sort_keys=True))
            return 0
        if crash_at == "after-claim":
            os._exit(CRASH_CODES[crash_at])

        queue.record_sink_effect(claimed["event_id"], claimed["payload"])
        if crash_at == "after-sink-before-ack":
            os._exit(CRASH_CODES[crash_at])

        queue.acknowledge(claimed["event_id"], claimed["lease_token"])
        if crash_at == "after-ack":
            os._exit(CRASH_CODES[crash_at])

        print(json.dumps({
            "claimed": True,
            "event_id": claimed["event_id"],
            "attempts": claimed["attempts"],
            "worker": owner,
        }, sort_keys=True))
        return 0


def _run_worker(database, owner, lease_seconds, crash_at, event_id=None, payload=None):
    command = [
        sys.executable, str(Path(__file__).resolve()), "--worker",
        "--db", str(database), "--owner", owner,
        "--lease-seconds", str(lease_seconds), "--crash-at", crash_at,
    ]
    if event_id is not None:
        command.extend(["--event-id", event_id])
    if payload is not None:
        command.extend(["--payload-json", json.dumps(payload, sort_keys=True)])
    return subprocess.run(command, capture_output=True, text=True, timeout=15)


def run_demo(database_path):
    database = Path(database_path).resolve()
    database.parent.mkdir(parents=True, exist_ok=True)
    database.unlink(missing_ok=True)
    Path(str(database) + "-wal").unlink(missing_ok=True)
    Path(str(database) + "-shm").unlink(missing_ok=True)
    # Leave enough wall-clock headroom for fresh Python worker startup and CI scheduling.
    # Expiry is still injected deterministically using a future recovery timestamp below.
    lease_seconds = 5.0
    started_at_utc = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

    with SQLiteDurableQueue(database) as queue:
        storage = {"journal_mode": queue.journal_mode, "synchronous": queue.synchronous}

    uncommitted = _run_worker(
        database, "worker-uncommitted", lease_seconds, "before-enqueue-commit",
        "evt-uncommitted", {"value": 0})
    with SQLiteDurableQueue(database) as queue:
        uncommitted_present = queue.get_event("evt-uncommitted") is not None
        uncommitted_integrity = queue.integrity_check()

    with SQLiteDurableQueue(database) as queue:
        queue.enqueue("evt-after-commit", {"value": 1})
    after_claim_crash = _run_worker(
        database, "worker-claim", lease_seconds, "after-claim")
    with SQLiteDurableQueue(database) as queue:
        claimed_state_before_recovery = queue.get_event("evt-after-commit")["state"]
        recovered_after_claim = queue.recover_expired_leases(now=time.time() + lease_seconds + 1)
    replay_after_claim = _run_worker(database, "worker-replay", lease_seconds, "none")
    with SQLiteDurableQueue(database) as queue:
        after_claim_event = queue.get_event("evt-after-commit")
        after_claim_counts = queue.counts()
        after_claim_integrity = queue.integrity_check()

    with SQLiteDurableQueue(database) as queue:
        queue.enqueue("evt-after-sink", {"value": 2})
    after_sink_crash = _run_worker(
        database, "worker-sink", lease_seconds, "after-sink-before-ack")
    with SQLiteDurableQueue(database) as queue:
        sink_receipts_before_retry = queue.counts()["sink_receipts"]
        recovered_after_sink = queue.recover_expired_leases(now=time.time() + lease_seconds + 1)
    replay_after_sink = _run_worker(database, "worker-sink-replay", lease_seconds, "none")
    with SQLiteDurableQueue(database) as queue:
        after_sink_event = queue.get_event("evt-after-sink")
        after_sink_counts = queue.counts()
        after_sink_integrity = queue.integrity_check()

    with SQLiteDurableQueue(database) as queue:
        queue.enqueue("evt-after-ack", {"value": 3})
    after_ack_crash = _run_worker(
        database, "worker-ack", lease_seconds, "after-ack")
    with SQLiteDurableQueue(database) as queue:
        after_ack_event = queue.get_event("evt-after-ack")
        after_ack_counts = queue.counts()
        after_ack_integrity = queue.integrity_check()
    no_pending_worker = _run_worker(database, "worker-final", lease_seconds, "none")

    scenarios = {
        "uncommitted_enqueue": {
            "process_exit_code": uncommitted.returncode,
            "event_present_after_restart": uncommitted_present,
            "expected_event_present": False,
            "integrity_check": uncommitted_integrity,
        },
        "committed_enqueue_and_crash_after_claim": {
            "crash_exit_code": after_claim_crash.returncode,
            "state_before_lease_recovery": claimed_state_before_recovery,
            "expired_leases_recovered": recovered_after_claim,
            "replay_exit_code": replay_after_claim.returncode,
            "event_state_after_recovery": after_claim_event["state"],
            "attempts": after_claim_event["attempts"],
            "sink_receipts": after_claim_counts["sink_receipts"],
            "integrity_check": after_claim_integrity,
        },
        "crash_after_sink_effect_before_ack": {
            "crash_exit_code": after_sink_crash.returncode,
            "sink_receipts_before_retry": sink_receipts_before_retry,
            "expired_leases_recovered": recovered_after_sink,
            "replay_exit_code": replay_after_sink.returncode,
            "event_state_after_retry": after_sink_event["state"],
            "delivery_attempts": after_sink_event["attempts"],
            "sink_receipts_after_retry": after_sink_counts["sink_receipts"],
            "integrity_check": after_sink_integrity,
        },
        "crash_after_ack_commit": {
            "crash_exit_code": after_ack_crash.returncode,
            "event_state_after_restart": after_ack_event["state"],
            "worker_exit_code_after_restart": no_pending_worker.returncode,
            "final_counts": after_ack_counts,
            "integrity_check": after_ack_integrity,
        },
    }
    expected = {
        "uncommitted_enqueue_rolled_back": uncommitted.returncode == 74 and not uncommitted_present and uncommitted_integrity["ok"],
        "claimed_message_recovered": after_claim_crash.returncode == 71 and recovered_after_claim == 1 and replay_after_claim.returncode == 0 and after_claim_event["state"] == "acked",
        "downstream_effect_idempotent_on_replay": after_sink_crash.returncode == 72 and recovered_after_sink == 1 and replay_after_sink.returncode == 0 and after_sink_event["attempts"] == 2 and after_sink_counts["sink_receipts"] == 2,
        "ack_commit_survives_process_exit": after_ack_crash.returncode == 73 and after_ack_event["state"] == "acked" and no_pending_worker.returncode == 0,
        "all_integrity_checks_ok": all(item["integrity_check"]["ok"] for item in scenarios.values()),
    }
    return {
        "report_schema_version": "1.0",
        "classification": "SYNTHETIC",
        "evidence_class": "synthetic",
        "data_origin": "synthetic",
        "measurement_scope": "local_sqlite_durable_queue_failure_injection",
        "production_performance_claim": False,
        "network_calls": 0,
        "control_write_count": 0,
        "storage": storage,
        "database_path": str(database),
        "execution": {
            "started_at_utc": started_at_utc,
            "ended_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "python_version": sys.version.split()[0],
            "crash_exit_codes": CRASH_CODES,
        },
        "scenarios": scenarios,
        "assertions": expected,
        "all_expected_behaviors_observed": all(expected.values()),
        "limitations": [
            "SQLite database is local to one host; this is not a distributed broker or multi-host queue",
            "os._exit simulates abrupt process termination, not kernel panic, OS crash, power loss or storage-controller failure",
            "filesystem, device cache, fsync implementation and hardware durability are not independently validated",
            "simulated_sink_receipts shares the local SQLite database and models an idempotent consumer; a real external side effect needs its own idempotency or transactional contract",
            "delivery is at-least-once across the sink-effect-before-ack crash window; duplicate delivery attempts are expected",
            "no OT protocol, network, broker, production database, physical servo, control loop or functional safety test",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--owner", default="worker-1")
    parser.add_argument("--lease-seconds", type=float, default=30.0)
    parser.add_argument("--crash-at", choices=("none", *CRASH_CODES.keys()), default="none")
    parser.add_argument("--event-id")
    parser.add_argument("--payload-json")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    if args.worker:
        return _worker(args.db, args.owner, args.lease_seconds, args.crash_at,
                       args.event_id, args.payload_json)
    if not args.demo:
        parser.error("select --demo or --worker")

    report = run_demo(args.db)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output) if args.output else None,
        "all_expected_behaviors_observed": report["all_expected_behaviors_observed"],
        "scenario_names": sorted(report["scenarios"]),
        "assertions": report["assertions"],
        "storage": report["storage"],
    }, ensure_ascii=False, sort_keys=True))
    return 0 if report["all_expected_behaviors_observed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
