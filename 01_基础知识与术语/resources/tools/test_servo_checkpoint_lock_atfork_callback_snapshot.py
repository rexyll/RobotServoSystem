"""POSIX integration tests for phase-local os.register_at_fork snapshots."""
import json
import os
import subprocess
import sys
import textwrap
import unittest


class AtForkSnapshotTests(unittest.TestCase):
    def helper(self, source):
        proc = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(source)],
            capture_output=True, text=True, timeout=10, check=False,
        )
        self.assertEqual(proc.returncode, 0, f"stdout={proc.stdout!r}; stderr={proc.stderr!r}")
        return json.loads(proc.stdout)

    @unittest.skipUnless(hasattr(os, "fork") and hasattr(os, "register_at_fork"), "requires POSIX at-fork hooks")
    def test_before_registration_is_deferred_but_later_after_phase_sees_new_callbacks(self):
        result = self.helper(r'''
            import json, os, warnings
            warnings.filterwarnings("ignore", category=DeprecationWarning)
            events, registered = [], False
            def late_before(): events.append("late_before")
            def late_parent(): events.append("late_parent")
            def late_child(): events.append("late_child")
            def before():
                global registered
                events.append("before")
                if not registered:
                    registered = True
                    os.register_at_fork(before=late_before, after_in_parent=late_parent, after_in_child=late_child)
            os.register_at_fork(before=before)
            def cycle():
                r, w = os.pipe()
                pid = os.fork()
                if pid == 0:
                    os.close(r)
                    os.write(w, json.dumps(events).encode())
                    os.close(w)
                    os._exit(0)
                os.close(w)
                _, status = os.waitpid(pid, 0)
                payload = os.read(r, 65536)
                os.close(r)
                parent = list(events)
                events.clear()
                if status:
                    raise RuntimeError(status)
                return parent, json.loads(payload)
            print(json.dumps({"first": cycle(), "second": cycle()}))
        ''')
        self.assertEqual(result, {
            "first": [["before", "late_parent"], ["before", "late_child"]],
            "second": [["late_before", "before", "late_parent"], ["late_before", "before", "late_child"]],
        })

    @unittest.skipUnless(hasattr(os, "fork") and hasattr(os, "register_at_fork"), "requires POSIX at-fork hooks")
    def test_parent_callback_registration_waits_for_next_parent_fork(self):
        result = self.helper(r'''
            import json, os, warnings
            warnings.filterwarnings("ignore", category=DeprecationWarning)
            events, registered = [], False
            def late(): events.append("late_parent")
            def original():
                global registered
                events.append("original_parent")
                if not registered:
                    registered = True
                    os.register_at_fork(after_in_parent=late)
            os.register_at_fork(after_in_parent=original)
            def cycle():
                pid = os.fork()
                if pid == 0:
                    os._exit(0)
                _, status = os.waitpid(pid, 0)
                if status:
                    raise RuntimeError(status)
                snapshot = list(events)
                events.clear()
                return snapshot
            print(json.dumps([cycle(), cycle()]))
        ''')
        self.assertEqual(result, [["original_parent"], ["original_parent", "late_parent"]])

    @unittest.skipUnless(hasattr(os, "fork") and hasattr(os, "register_at_fork"), "requires POSIX at-fork hooks")
    def test_child_callback_registration_waits_for_next_fork_in_child(self):
        result = self.helper(r'''
            import json, os, warnings
            warnings.filterwarnings("ignore", category=DeprecationWarning)
            events, registered = [], False
            def late(): events.append("late_child")
            def original():
                global registered
                events.append("original_child")
                if not registered:
                    registered = True
                    os.register_at_fork(after_in_child=late)
            os.register_at_fork(after_in_child=original)
            r, w = os.pipe()
            pid = os.fork()
            if pid == 0:
                os.close(r)
                events.clear()
                grandchild = os.fork()
                if grandchild == 0:
                    os.write(w, json.dumps(["grandchild", events]).encode() + b"\n")
                    os.close(w)
                    os._exit(0)
                _, status = os.waitpid(grandchild, 0)
                if status:
                    os._exit(21)
                os.write(w, json.dumps(["child", events]).encode() + b"\n")
                os.close(w)
                os._exit(0)
            os.close(w)
            _, status = os.waitpid(pid, 0)
            if status:
                raise RuntimeError(status)
            chunks = []
            while True:
                part = os.read(r, 65536)
                if not part:
                    break
                chunks.append(part)
            os.close(r)
            print(json.dumps([json.loads(line) for line in b"".join(chunks).splitlines()]))
        ''')
        self.assertEqual(result, [["grandchild", ["original_child", "late_child"]], ["child", []]])


if __name__ == "__main__":
    unittest.main(verbosity=2)
