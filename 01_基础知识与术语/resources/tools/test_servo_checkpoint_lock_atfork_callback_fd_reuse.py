"""Linux/CPython tests for at-fork callback ordering and stale FD captures."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        written = os.write(fd, view)
        view = view[written:]


def _callback_order_helper() -> int:
    read_fd, write_fd = os.pipe()
    for marker in (b"A", b"B", b"C"):
        os.register_at_fork(after_in_child=lambda value=marker: _write_all(write_fd, value))

    for _ in range(2):
        pid = os.fork()
        if pid == 0:
            _write_all(write_fd, b"R")
            os._exit(0)
        _, status = os.waitpid(pid, 0)
        if status != 0:
            raise RuntimeError(f"fork child exited abnormally: status={status}")

    os.close(write_fd)
    chunks = []
    while True:
        chunk = os.read(read_fd, 4096)
        if not chunk:
            break
        chunks.append(chunk)
    os.close(read_fd)
    actual = b"".join(chunks)
    expected = b"ABCRABCR"
    if actual != expected:
        raise AssertionError(f"callback order/persistence mismatch: {actual!r} != {expected!r}")
    print(f"PASS: after_in_child callbacks run in registration order and persist: {actual!r}")
    return 0


def _reuse_helper(mode: str, directory: str) -> int:
    root = Path(directory)
    original = root / "original.lock"
    replacement = root / "replacement.data"
    original.write_bytes(b"lock")
    replacement.write_bytes(b"replacement")
    report_r, report_w = os.pipe()

    fd = os.open(original, os.O_RDONLY)
    captured_fd = fd

    if mode == "unsafe_stale_integer":
        def after_child() -> None:
            os.close(captured_fd)
    elif mode == "managed_owner_state":
        class FdOwner:
            def __init__(self, value: int) -> None:
                self.fd = value

            def close(self) -> None:
                current = self.fd
                self.fd = -1
                if current >= 0:
                    os.close(current)

        owner = FdOwner(fd)

        def after_child() -> None:
            current = owner.fd
            if current >= 0:
                owner.fd = -1
                os.close(current)
    else:
        raise ValueError(mode)

    os.register_at_fork(after_in_child=after_child)

    if mode == "managed_owner_state":
        owner.close()
    else:
        os.close(fd)

    replacement_fd = os.open(replacement, os.O_RDONLY)
    if replacement_fd != captured_fd:
        raise AssertionError(
            f"test precondition failed: expected fd reuse {captured_fd}, got {replacement_fd}"
        )

    pid = os.fork()
    if pid == 0:
        try:
            try:
                st = os.fstat(replacement_fd)
                state = b"open" if st.st_size == len(b"replacement") else b"wrong-file"
            except OSError:
                state = b"closed"
            _write_all(report_w, state)
            os._exit(0)
        except BaseException:
            os._exit(90)

    os.close(report_w)
    _, status = os.waitpid(pid, 0)
    if status != 0:
        raise RuntimeError(f"child exited abnormally: status={status}")
    child_state = os.read(report_r, 100)
    os.close(report_r)
    parent_still_open = os.fstat(replacement_fd).st_size == len(b"replacement")
    os.close(replacement_fd)

    expected = b"closed" if mode == "unsafe_stale_integer" else b"open"
    if child_state != expected or not parent_still_open:
        raise AssertionError(
            f"mode={mode}: child_state={child_state!r}, parent_still_open={parent_still_open}"
        )
    print(
        f"PASS: mode={mode}; reused_fd={replacement_fd}; child_state={child_state.decode()}; "
        f"parent_state=open"
    )
    return 0


def _helper_main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[1] == "--callback-order-helper":
        return _callback_order_helper()
    if len(argv) == 4 and argv[1] == "--reuse-helper":
        return _reuse_helper(argv[2], argv[3])
    raise ValueError(f"invalid helper args: {argv!r}")


class AtForkCallbackFdReuseTests(unittest.TestCase):
    def _run_helper(self, *args: str) -> str:
        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"helper failed\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )
        return result.stdout

    def test_after_in_child_callbacks_run_in_order_and_persist_across_forks(self) -> None:
        if not sys.platform.startswith("linux"):
            self.skipTest("requires Linux os.fork")
        output = self._run_helper("--callback-order-helper")
        self.assertIn("ABCRABCR", output)

    def test_stale_captured_fd_number_can_close_reused_unrelated_fd(self) -> None:
        if not sys.platform.startswith("linux"):
            self.skipTest("requires Linux os.fork")
        with tempfile.TemporaryDirectory(prefix="servo-atfork-stale-fd-") as directory:
            output = self._run_helper("--reuse-helper", "unsafe_stale_integer", directory)
        self.assertIn("child_state=closed", output)

    def test_managed_owner_state_avoids_closing_reused_unrelated_fd(self) -> None:
        if not sys.platform.startswith("linux"):
            self.skipTest("requires Linux os.fork")
        with tempfile.TemporaryDirectory(prefix="servo-atfork-managed-fd-") as directory:
            output = self._run_helper("--reuse-helper", "managed_owner_state", directory)
        self.assertIn("child_state=open", output)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].startswith("--"):
        raise SystemExit(_helper_main(sys.argv))
    unittest.main(verbosity=2)
