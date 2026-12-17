from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def _hook_recorder(events: list[str], unraisable: list[dict[str, str]]):
    def record(args) -> None:
        events.append("unraisable")
        obj = args.object
        unraisable.append(
            {
                "exception": type(args.exc_value).__name__,
                "message": str(args.exc_value),
                "callback": getattr(obj, "__name__", type(obj).__name__),
            }
        )
    return record


def _before_exception_helper(directory: str) -> int:
    events: list[str] = []
    unraisable: list[dict[str, str]] = []
    read_fd, write_fd = os.pipe()
    sys.unraisablehook = _hook_recorder(events, unraisable)

    def before_tail() -> None:
        events.append("before_tail")

    def before_raises() -> None:
        events.append("before_raises")
        raise RuntimeError("before callback failed")

    def after_parent() -> None:
        events.append("after_parent")

    def after_child() -> None:
        events.append("after_child")

    # before callbacks are run in reverse registration order.
    os.register_at_fork(before=before_tail)
    os.register_at_fork(before=before_raises)
    os.register_at_fork(after_in_parent=after_parent, after_in_child=after_child)

    pid = os.fork()
    if pid == 0:
        payload = {
            "events": events,
            "unraisable": unraisable,
        }
        os.write(write_fd, json.dumps(payload, sort_keys=True).encode("utf-8"))
        os._exit(0)

    _, status = os.waitpid(pid, 0)
    os.close(write_fd)
    child_payload = json.loads(os.read(read_fd, 8192).decode("utf-8"))
    os.close(read_fd)
    if status != 0:
        raise RuntimeError(f"child exited with status {status}")

    expected_parent_events = ["before_raises", "unraisable", "before_tail", "after_parent"]
    expected_child_events = ["before_raises", "unraisable", "before_tail", "after_child"]
    if events != expected_parent_events:
        raise AssertionError(f"parent events: {events!r} != {expected_parent_events!r}")
    if child_payload["events"] != expected_child_events:
        raise AssertionError(
            f"child events: {child_payload['events']!r} != {expected_child_events!r}"
        )
    if len(unraisable) != 1 or unraisable[0]["message"] != "before callback failed":
        raise AssertionError(f"parent unraisable record: {unraisable!r}")
    if child_payload["unraisable"] != unraisable:
        raise AssertionError(f"child inherited unexpected hook state: {child_payload['unraisable']!r}")
    print("PASS: before exception was unraisable; later before callback ran; fork and after callbacks proceeded")
    return 0


def _after_exception_helper(directory: str) -> int:
    parent_events: list[str] = []
    parent_unraisable: list[dict[str, str]] = []
    child_events: list[str] = []
    child_unraisable: list[dict[str, str]] = []
    read_fd, write_fd = os.pipe()
    sys.unraisablehook = _hook_recorder(parent_events, parent_unraisable)

    def child_hook(args) -> None:
        child_events.append("unraisable")
        obj = args.object
        child_unraisable.append(
            {
                "exception": type(args.exc_value).__name__,
                "message": str(args.exc_value),
                "callback": getattr(obj, "__name__", type(obj).__name__),
            }
        )

    def switch_child_hook() -> None:
        sys.unraisablehook = child_hook

    def bad_parent() -> None:
        parent_events.append("bad_parent")
        raise RuntimeError("parent after callback failed")

    def tail_parent() -> None:
        parent_events.append("tail_parent")

    def bad_child() -> None:
        child_events.append("bad_child")
        raise ValueError("child after callback failed")

    def tail_child() -> None:
        child_events.append("tail_child")

    # after callbacks run in registration order; an exception is reported as
    # unraisable and does not stop subsequent callbacks in that process.
    os.register_at_fork(after_in_child=switch_child_hook)
    os.register_at_fork(after_in_parent=bad_parent, after_in_child=bad_child)
    os.register_at_fork(after_in_parent=tail_parent, after_in_child=tail_child)

    pid = os.fork()
    if pid == 0:
        payload = {"events": child_events, "unraisable": child_unraisable}
        os.write(write_fd, json.dumps(payload, sort_keys=True).encode("utf-8"))
        os._exit(0)

    _, status = os.waitpid(pid, 0)
    os.close(write_fd)
    child_payload = json.loads(os.read(read_fd, 8192).decode("utf-8"))
    os.close(read_fd)
    if status != 0:
        raise RuntimeError(f"child exited with status {status}")

    expected_parent_events = ["bad_parent", "unraisable", "tail_parent"]
    expected_child_events = ["bad_child", "unraisable", "tail_child"]
    if parent_events != expected_parent_events:
        raise AssertionError(f"parent events: {parent_events!r} != {expected_parent_events!r}")
    if child_payload["events"] != expected_child_events:
        raise AssertionError(
            f"child events: {child_payload['events']!r} != {expected_child_events!r}"
        )
    if len(parent_unraisable) != 1 or parent_unraisable[0]["message"] != "parent after callback failed":
        raise AssertionError(f"parent unraisable record: {parent_unraisable!r}")
    if len(child_payload["unraisable"]) != 1 or child_payload["unraisable"][0]["message"] != "child after callback failed":
        raise AssertionError(f"child unraisable record: {child_payload['unraisable']!r}")
    print("PASS: parent/child after exceptions were unraisable; later callbacks still ran")
    return 0


class AtForkCallbackExceptionTests(unittest.TestCase):
    def _run_helper(self, mode: str) -> str:
        with tempfile.TemporaryDirectory(prefix=f"servo-atfork-exception-{mode}-") as directory:
            result = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--helper", mode, directory],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        self.assertEqual(result.returncode, 0, f"stdout={result.stdout}\nstderr={result.stderr}")
        return result.stdout

    def test_before_callback_exception_does_not_cancel_fork(self) -> None:
        if not sys.platform.startswith("linux"):
            self.skipTest("requires Linux os.fork")
        self.assertIn("fork and after callbacks proceeded", self._run_helper("before"))

    def test_parent_and_child_after_exceptions_do_not_stop_later_callbacks(self) -> None:
        if not sys.platform.startswith("linux"):
            self.skipTest("requires Linux os.fork")
        self.assertIn("parent/child after exceptions were unraisable", self._run_helper("after"))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--helper":
        raise SystemExit(_before_exception_helper(sys.argv[3]) if sys.argv[2] == "before" else _after_exception_helper(sys.argv[3]))
    unittest.main(verbosity=2)
