"""POSIX integration tests for duplicate and recursive at-fork registration."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
import unittest


class AtForkDuplicateRegistrationTests(unittest.TestCase):
    def run_helper(self, source: str) -> object:
        completed = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(source)],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(
            completed.returncode,
            0,
            msg=f"helper exited {completed.returncode}; stdout={completed.stdout!r}; "
            f"stderr={completed.stderr!r}",
        )
        try:
            return json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            self.fail(
                f"helper did not emit valid JSON: {exc}; "
                f"stdout={completed.stdout!r}; stderr={completed.stderr!r}"
            )

    @unittest.skipUnless(
        hasattr(os, "fork") and hasattr(os, "register_at_fork"),
        "requires POSIX fork and at-fork hooks",
    )
    def test_same_callable_registered_twice_runs_twice_in_each_phase(self) -> None:
        result = self.run_helper(
            r'''
            import json, os, warnings
            warnings.filterwarnings("ignore", category=DeprecationWarning)
            counts = {"before": 0, "parent": 0, "child": 0}
            events = []

            def before():
                counts["before"] += 1
                events.append(f"before:{counts['before']}")

            def parent_after():
                counts["parent"] += 1
                events.append(f"parent:{counts['parent']}")

            def child_after():
                counts["child"] += 1
                events.append(f"child:{counts['child']}")

            for _ in range(2):
                os.register_at_fork(
                    before=before,
                    after_in_parent=parent_after,
                    after_in_child=child_after,
                )

            read_fd, write_fd = os.pipe()
            pid = os.fork()
            if pid == 0:
                os.close(read_fd)
                payload = json.dumps(events).encode("utf-8")
                os.write(write_fd, payload)
                os.close(write_fd)
                os._exit(0)

            os.close(write_fd)
            _, status = os.waitpid(pid, 0)
            child_payload = os.read(read_fd, 65536)
            os.close(read_fd)
            if status:
                raise RuntimeError(f"child status={status}")
            print(json.dumps({"parent": events, "child": json.loads(child_payload)}))
            '''
        )

        self.assertEqual(
            result,
            {
                "parent": ["before:1", "before:2", "parent:1", "parent:2"],
                "child": ["before:1", "before:2", "child:1", "child:2"],
            },
        )

    @unittest.skipUnless(
        hasattr(os, "fork") and hasattr(os, "register_at_fork"),
        "requires POSIX fork and at-fork hooks",
    )
    def test_callback_registering_itself_causes_geometric_growth(self) -> None:
        result = self.run_helper(
            r'''
            import json, os, warnings
            warnings.filterwarnings("ignore", category=DeprecationWarning)
            total = 0
            per_fork = []

            def self_registering_parent_callback():
                global total
                total += 1
                os.register_at_fork(after_in_parent=self_registering_parent_callback)

            os.register_at_fork(after_in_parent=self_registering_parent_callback)

            for _ in range(4):
                before = total
                pid = os.fork()
                if pid == 0:
                    os._exit(0)
                _, status = os.waitpid(pid, 0)
                if status:
                    raise RuntimeError(f"child status={status}")
                per_fork.append(total - before)

            print(json.dumps({"per_fork": per_fork, "total": total}))
            '''
        )

        self.assertEqual(result, {"per_fork": [1, 2, 4, 8], "total": 15})


if __name__ == "__main__":
    unittest.main(verbosity=2)
