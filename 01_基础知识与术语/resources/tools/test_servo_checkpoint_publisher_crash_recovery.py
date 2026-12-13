import fcntl
import hashlib
import multiprocessing
import os
import tempfile
import unittest
from pathlib import Path


def crash_writer(target, staging, lock_path, payload, after_replace):
    with Path(lock_path).open("a+b") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        with Path(staging).open("wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if after_replace:
            os.replace(staging, target)
            os._exit(87)
        os._exit(86)


def hold_staging(lock_path, staging, ready, release):
    with Path(lock_path).open("a+b") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        Path(staging).write_bytes(b"live")
        ready.set()
        release.wait(10)


def cleanup(lock_path, target, candidates):
    with Path(lock_path).open("a+b") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "LOCK_BUSY"
        for candidate in candidates:
            Path(candidate).unlink(missing_ok=True)
        assert Path(target).exists()
        return "CLEANED"


def retry(target, staging, lock_path, payload, old_digest):
    with Path(lock_path).open("a+b") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        digest = hashlib.sha256(payload).hexdigest()
        if Path(target).exists():
            current_digest = hashlib.sha256(Path(target).read_bytes()).hexdigest()
            if current_digest == digest:
                return "IDEMPOTENT"
            if current_digest != old_digest:
                return "CONFLICT"
        Path(staging).write_bytes(payload)
        with Path(staging).open("rb") as stream:
            os.fsync(stream.fileno())
        os.replace(staging, target)
        return "PUBLISHED"


@unittest.skipUnless(os.name == "posix", "requires POSIX flock")
class PublisherCrashTests(unittest.TestCase):
    def test_crash_before_replace_and_retry(self):
        self._crash_case(False)

    def test_crash_after_replace_and_idempotent_retry(self):
        self._crash_case(True)

    def _crash_case(self, after_replace):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target, staging, lock = root/"target.json", root/"target.part", root/"publish.lock"
            old, new = b'{"version":1}', b'{"version":2}'
            target.write_bytes(old)
            child = multiprocessing.Process(target=crash_writer, args=(str(target), str(staging), str(lock), new, after_replace))
            child.start()
            child.join(10)
            self.assertFalse(child.is_alive())
            self.assertEqual(child.exitcode, 87 if after_replace else 86)
            self.assertEqual(target.read_bytes(), new if after_replace else old)
            if not after_replace:
                self.assertTrue(staging.exists())
            else:
                self.assertFalse(staging.exists())
            with lock.open("a+b") as stream:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
            result = retry(target, root/"retry.part", lock, new, hashlib.sha256(old).hexdigest())
            self.assertEqual(result, "IDEMPOTENT" if after_replace else "PUBLISHED")
            self.assertEqual(target.read_bytes(), new)
            if staging.exists():
                self.assertEqual(cleanup(lock, target, [str(staging)]), "CLEANED")
            self.assertFalse(staging.exists())

    def test_cleanup_waits_for_lock_and_preserves_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target, lock = root/"target", root/"publish.lock"
            live, stale = root/"live.part", root/"stale.part"
            target.write_bytes(b"valid-target")
            stale.write_bytes(b"stale")
            ready, release = multiprocessing.Event(), multiprocessing.Event()
            child = multiprocessing.Process(target=hold_staging, args=(str(lock), str(live), ready, release))
            child.start()
            self.assertTrue(ready.wait(5))
            self.assertEqual(cleanup(lock, target, [str(stale)]), "LOCK_BUSY")
            self.assertTrue(live.exists())
            self.assertTrue(stale.exists())
            release.set()
            child.join(10)
            self.assertFalse(child.is_alive())
            self.assertEqual(child.exitcode, 0)
            self.assertEqual(cleanup(lock, target, [str(live), str(stale)]), "CLEANED")
            self.assertFalse(live.exists())
            self.assertFalse(stale.exists())
            self.assertEqual(target.read_bytes(), b"valid-target")


if __name__ == "__main__":
    unittest.main()
