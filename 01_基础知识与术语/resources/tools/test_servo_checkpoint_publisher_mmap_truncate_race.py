#!/usr/bin/env python3
"""Isolated Linux stress probes for mmap access racing with in-place truncate."""
from __future__ import annotations

import json
import mmap
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path


IS_LINUX = sys.platform == "linux"


@unittest.skipUnless(IS_LINUX, "Linux is required for file mmap/SIGBUS semantics")
class MmapTruncateRaceTests(unittest.TestCase):
    def test_concurrent_truncate_race_isolated_in_repeated_children(self) -> None:
        page = mmap.PAGESIZE
        size = 8 * page
        child = r"""
import json
import mmap
import os
import sys
import threading
import time

path = sys.argv[1]
size = int(sys.argv[2])
page = mmap.PAGESIZE
fd = os.open(path, os.O_RDWR)
mapping = mmap.mmap(fd, size, access=mmap.ACCESS_READ)
start = threading.Event()
done = threading.Event()
cycles = 180

def truncate_loop():
    start.wait()
    for _ in range(cycles):
        os.ftruncate(fd, 0)
        time.sleep(0.0002)
        os.ftruncate(fd, size)
        time.sleep(0.0001)
    done.set()

worker = threading.Thread(target=truncate_loop, daemon=True)
worker.start()
sys.stdout.write("race-started\n")
sys.stdout.flush()
start.set()
reads = 0
while not done.is_set():
    for offset in range(0, size, page):
        if done.is_set():
            break
        # A concurrent shrink may make this mapped page inaccessible.
        _ = mapping[offset]
        reads += 1
worker.join()
print(json.dumps({"truncate_cycles": cycles, "read_attempts": reads}), flush=True)
mapping.close()
os.close(fd)
"""
        outcomes: list[str] = []
        with tempfile.TemporaryDirectory(prefix="servo-mmap-truncate-race-") as temp:
            root = Path(temp)
            for trial in range(3):
                path = root / f"checkpoint-{trial}.bin"
                path.write_bytes(b"R" * size)
                with self.subTest(trial=trial):
                    result = subprocess.run(
                        [sys.executable, "-c", child, str(path), str(size)],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        check=False,
                        timeout=8,
                    )
                    self.assertIn(
                        "race-started",
                        result.stdout,
                        msg=f"child did not enter the race: {result.stdout!r}, {result.stderr!r}",
                    )
                    if result.returncode == -signal.SIGBUS:
                        # The reader faulted while the backing inode was too short.
                        outcomes.append("SIGBUS")
                        continue
                    self.assertEqual(
                        result.returncode,
                        0,
                        msg=(
                            "race child may finish normally or be terminated by SIGBUS; "
                            f"returncode={result.returncode}, stdout={result.stdout!r}, "
                            f"stderr={result.stderr!r}"
                        ),
                    )
                    summary = json.loads(result.stdout.strip().splitlines()[-1])
                    self.assertEqual(summary["truncate_cycles"], 180)
                    self.assertGreater(summary["read_attempts"], 0)
                    outcomes.append("completed")
        # This is an observation test, not a deterministic reproducer. A clean
        # trial means only that its schedule did not hit a fatal access window.
        self.assertEqual(len(outcomes), 3)
        print(f"concurrent mmap/truncate trial outcomes: {outcomes}")

    def test_repeated_atomic_replace_keeps_original_mapping_readable(self) -> None:
        page = mmap.PAGESIZE
        size = 8 * page
        old_payload = b"O" * size
        with tempfile.TemporaryDirectory(prefix="servo-mmap-replace-race-") as temp:
            root = Path(temp)
            target = root / "checkpoint.bin"
            target.write_bytes(old_payload)
            fd = os.open(target, os.O_RDONLY)
            mapping = None
            finished = threading.Event()
            started = threading.Event()
            failures: list[str] = []
            checks: list[int] = []
            reader: threading.Thread | None = None
            try:
                mapping = mmap.mmap(fd, size, access=mmap.ACCESS_READ)

                def read_old_mapping() -> None:
                    started.set()
                    while not finished.is_set():
                        for offset in (0, page, 4 * page, size - 1):
                            if mapping[offset] != old_payload[offset]:
                                failures.append(f"byte changed at offset {offset}")
                                return
                            checks.append(offset)

                reader = threading.Thread(target=read_old_mapping, daemon=True)
                reader.start()
                self.assertTrue(started.wait(timeout=2))
                for generation in range(1, 129):
                    stage = root / f"checkpoint-{generation}.stage"
                    stage.write_bytes(bytes([generation % 251]) * size)
                    os.replace(stage, target)
                    time.sleep(0)
                finished.set()
                reader.join(timeout=2)
                self.assertFalse(reader.is_alive(), "reader thread did not stop")
                self.assertFalse(failures, failures)
                self.assertGreater(len(checks), 0)
                self.assertEqual(mapping[:], old_payload)
                self.assertEqual(target.read_bytes(), bytes([128 % 251]) * size)
            finally:
                finished.set()
                if reader is not None:
                    reader.join(timeout=2)
                if mapping is not None:
                    mapping.close()
                os.close(fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
