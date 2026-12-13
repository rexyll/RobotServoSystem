import fcntl
import hashlib
import json
import multiprocessing
import os
import tempfile
import time
import unittest
from pathlib import Path


def _publisher(source, destination, expected_sha, start_event, results, label, corrupt=False):
    source = Path(source)
    destination = Path(destination)
    staging = destination.parent / (destination.name + "." + label + ".part")
    lock_path = destination.parent / (destination.name + ".publish.lock")
    raw = source.read_bytes()
    if corrupt:
        damaged = bytearray(raw)
        damaged[len(damaged) // 2] ^= 1
        raw = bytes(damaged)
    start_event.wait(10)
    try:
        with staging.open("xb") as stream:
            chunk = max(1, len(raw) // 7)
            for offset in range(0, len(raw), chunk):
                stream.write(raw[offset:offset + chunk])
                stream.flush()
                time.sleep(0.002)
            os.fsync(stream.fileno())
        digest = hashlib.sha256(staging.read_bytes()).hexdigest()
        if digest != expected_sha:
            staging.unlink(missing_ok=True)
            results.put((label, "REJECTED_DIGEST", digest))
            return
        with lock_path.open("a+b") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            if destination.exists():
                current = hashlib.sha256(destination.read_bytes()).hexdigest()
                if current == expected_sha:
                    outcome = "IDEMPOTENT_DUPLICATE"
                else:
                    outcome = "REJECTED_CONFLICT"
            else:
                os.replace(staging, destination)
                outcome = "PUBLISHED"
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
        staging.unlink(missing_ok=True)
        results.put((label, outcome, hashlib.sha256(destination.read_bytes()).hexdigest()))
    except Exception as exc:
        staging.unlink(missing_ok=True)
        results.put((label, "ERROR", repr(exc)))


class ConcurrentCheckpointPublishTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "requires POSIX flock and atomic same-directory replace")
    def test_concurrent_duplicate_publish_and_corrupt_conflict_preserve_valid_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source-checkpoint.json"
            target = root / "receiver-checkpoint.json"
            # Immutable synthetic checkpoint bytes are used to isolate the receiver
            # publication race; loader semantics are covered by the transfer test.
            payload = {
                "format_version": 1,
                "status": "IN_PROGRESS",
                "run_definition_sha256": "a" * 64,
                "source_fingerprint_sha256": "b" * 64,
                "environment": {"python_implementation": "CPython"},
                "resume_count": 0,
                "replicate_cache": {"attempt_records": [1, 2, 3, 4, 5]},
            }
            source.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
            expected = hashlib.sha256(source.read_bytes()).hexdigest()
            event = multiprocessing.Event()
            results = multiprocessing.Queue()
            processes = [
                multiprocessing.Process(
                    target=_publisher,
                    args=(source, target, expected, event, results, "duplicate-a", False),
                ),
                multiprocessing.Process(
                    target=_publisher,
                    args=(source, target, expected, event, results, "duplicate-b", False),
                ),
                multiprocessing.Process(
                    target=_publisher,
                    args=(source, target, expected, event, results, "corrupt-c", True),
                ),
            ]
            for process in processes:
                process.start()
            event.set()
            for process in processes:
                process.join(20)
                self.assertFalse(process.is_alive(), "publisher process timed out")
                self.assertEqual(process.exitcode, 0)
            outcomes = [results.get(timeout=5) for _ in processes]
            self.assertEqual(len(outcomes), 3)
            self.assertEqual(
                sorted(item[1] for item in outcomes),
                ["IDEMPOTENT_DUPLICATE", "PUBLISHED", "REJECTED_DIGEST"],
            )
            self.assertTrue(target.exists())
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), expected)
            self.assertEqual(target.read_bytes(), source.read_bytes())
            self.assertFalse(list(root.glob("*.part")))
            # The lock file is coordination metadata, not checkpoint content.
            self.assertTrue((root / "receiver-checkpoint.json.publish.lock").exists())


if __name__ == "__main__":
    unittest.main()
