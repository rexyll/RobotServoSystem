"""POSIX/CPython tests for at-fork callback owner lifetime retention."""
from __future__ import annotations

import gc
import json
import os
import subprocess
import sys
import textwrap
import unittest


class AtForkCallbackRetentionTests(unittest.TestCase):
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
            msg=(
                f"helper exited {completed.returncode}; "
                f"stdout={completed.stdout!r}; stderr={completed.stderr!r}"
            ),
        )
        try:
            return json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            self.fail(
                f"helper did not emit valid JSON: {exc}; "
                f"stdout={completed.stdout!r}; stderr={completed.stderr!r}"
            )

    @unittest.skipUnless(
        os.name == "posix"
        and hasattr(os, "register_at_fork")
        and sys.implementation.name == "cpython",
        "requires POSIX CPython os.register_at_fork",
    )
    def test_registered_bound_method_and_closure_retain_owner_and_fd(self) -> None:
        result = self.run_helper(
            r'''
            import gc, json, os, tempfile, weakref

            class Owner:
                def __init__(self):
                    self.resource = tempfile.TemporaryFile()

                def callback(self):
                    return self.resource.fileno()

            def register_bound_method():
                owner = Owner()
                owner_ref = weakref.ref(owner)
                fd = owner.resource.fileno()
                os.register_at_fork(after_in_parent=owner.callback)
                return owner_ref, fd

            def register_closure():
                owner = Owner()
                owner_ref = weakref.ref(owner)
                fd = owner.resource.fileno()

                def callback():
                    return owner.resource.fileno()

                os.register_at_fork(after_in_parent=callback)
                return owner_ref, fd

            def make_unregistered_owner():
                owner = Owner()
                return weakref.ref(owner), owner.resource.fileno()

            bound_ref, bound_fd = register_bound_method()
            closure_ref, closure_fd = register_closure()
            unregistered_ref, unregistered_fd = make_unregistered_owner()
            gc.collect()

            def fd_open(fd):
                try:
                    os.fstat(fd)
                    return True
                except OSError:
                    return False

            print(json.dumps({
                "bound_owner_alive": bound_ref() is not None,
                "closure_owner_alive": closure_ref() is not None,
                "unregistered_owner_alive": unregistered_ref() is not None,
                "bound_fd_open": fd_open(bound_fd),
                "closure_fd_open": fd_open(closure_fd),
                "unregistered_fd_open": fd_open(unregistered_fd),
                "unregister_api_present": hasattr(os, "unregister_at_fork"),
            }))
            '''
        )
        self.assertEqual(
            result,
            {
                "bound_owner_alive": True,
                "closure_owner_alive": True,
                "unregistered_owner_alive": False,
                "bound_fd_open": True,
                "closure_fd_open": True,
                "unregistered_fd_open": False,
                "unregister_api_present": False,
            },
        )

    @unittest.skipUnless(
        os.name == "posix"
        and hasattr(os, "register_at_fork")
        and sys.implementation.name == "cpython",
        "requires POSIX CPython os.register_at_fork",
    )
    def test_transient_registered_owners_accumulate_until_interpreter_exit(self) -> None:
        result = self.run_helper(
            r'''
            import gc, json, os, tempfile, weakref

            class Owner:
                def __init__(self):
                    self.resource = tempfile.TemporaryFile()

                def callback(self):
                    return self.resource.fileno()

            refs = []
            fds = []
            for _ in range(6):
                owner = Owner()
                refs.append(weakref.ref(owner))
                fds.append(owner.resource.fileno())
                os.register_at_fork(after_in_parent=owner.callback)
                del owner

            gc.collect()
            retained = sum(ref() is not None for ref in refs)
            open_fds = 0
            for fd in fds:
                try:
                    os.fstat(fd)
                    open_fds += 1
                except OSError:
                    pass
            print(json.dumps({
                "owners_retained": retained,
                "fds_open": open_fds,
                "registered": len(refs),
            }))
            '''
        )
        self.assertEqual(result, {"owners_retained": 6, "fds_open": 6, "registered": 6})


if __name__ == "__main__":
    unittest.main(verbosity=2)
