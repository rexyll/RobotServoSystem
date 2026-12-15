#!/usr/bin/env python3
"""Command-level TPM persistent-handle lifecycle using swtpm (software TPM only)."""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

PARENT_HANDLE = "0x81000042"
PERSISTENT_HANDLE = "0x81010042"
TOOLS = (
    "swtpm", "tpm2_startup", "tpm2_shutdown", "tpm2_createprimary",
    "tpm2_create", "tpm2_load", "tpm2_evictcontrol", "tpm2_readpublic", "tpm2_flushcontext",
    "tpm2_getcap",
)


class SwtpmSession:
    def __init__(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-swtpm-tpm2-")
        self.root = Path(self.temp.name)
        self.state = self.root / "state"
        self.state.mkdir()
        self.sock = self.root / "tpm.sock"
        self.ctrl = Path(str(self.sock) + ".ctrl")
        self.proc: subprocess.Popen[bytes] | None = None
        self.work = self.root / "work"
        self.work.mkdir()
        self.env = os.environ.copy()
        self.env["TPM2TOOLS_TCTI"] = f"swtpm:path={self.sock}"

    def start_server(self) -> None:
        for path in (self.sock, self.ctrl):
            try:
                path.unlink()
            except FileNotFoundError:
                pass
        command = [
            "swtpm", "socket", "--tpm2",
            "--tpmstate", f"dir={self.state}",
            "--server", f"type=unixio,path={self.sock}",
            "--ctrl", f"type=unixio,path={self.ctrl}",
            "--flags", "not-need-init",
        ]
        self.proc = subprocess.Popen(
            command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, close_fds=True
        )
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                details = self.proc.stderr.read().decode(errors="replace") if self.proc.stderr else ""
                self.stop_server()
                raise RuntimeError(f"swtpm exited during startup: {details}")
            if self.sock.exists() and self.ctrl.exists():
                return
            time.sleep(0.05)
        self.stop_server()
        raise RuntimeError("swtpm UnixIO sockets did not become ready")

    def stop_server(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=3)
        if self.proc is not None and self.proc.stderr is not None and not self.proc.stderr.closed:
            self.proc.stderr.close()
        self.proc = None

    def __enter__(self) -> "SwtpmSession":
        self.start_server()
        try:
            self.run("tpm2_startup", "-c")
        except BaseException:
            self.close()
            raise
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    def close(self) -> None:
        self.stop_server()
        self.temp.cleanup()

    def run(self, *args: str, expected: bool = True) -> subprocess.CompletedProcess[str]:
        command = list(args)
        result = subprocess.run(
            command, cwd=self.work, env=self.env, capture_output=True,
            text=True, timeout=20
        )
        if expected and result.returncode != 0:
            raise AssertionError(
                f"command failed ({result.returncode}): {' '.join(command)}\n"
                f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
            )
        return result

    def create_primary(self) -> None:
        # Keep the parent persistent; release its transient context before child loads.
        self.run("tpm2_createprimary", "-C", "o", "-c", "primary.ctx")
        self.run("tpm2_evictcontrol", "-C", "o", "-c", "primary.ctx", PARENT_HANDLE)
        self.run("tpm2_flushcontext", "-t")

    def create_and_persist_key(self, label: str, handle: str = PERSISTENT_HANDLE) -> bytes:
        self.run(
            "tpm2_create", "-C", PARENT_HANDLE, "-G", "hmac",
            "-g", "sha256", "-a",
            "fixedtpm|fixedparent|sensitivedataorigin|userwithauth|sign",
            "-u", f"{label}.pub", "-r", f"{label}.priv"
        )
        self.run(
            "tpm2_load", "-C", PARENT_HANDLE, "-u", f"{label}.pub",
            "-r", f"{label}.priv", "-c", f"{label}.ctx", "-n", f"{label}.loaded-name"
        )
        self.run("tpm2_evictcontrol", "-C", "o", "-c", f"{label}.ctx", handle)
        return (self.work / f"{label}.loaded-name").read_bytes()

    def read_public(self, label: str, handle: str = PERSISTENT_HANDLE) -> tuple[bytes, bytes, bytes]:
        self.run(
            "tpm2_readpublic", "-c", handle,
            "-n", f"{label}.read-name", "-q", f"{label}.qualified-name",
            "-o", f"{label}.public.yaml"
        )
        return (
            (self.work / f"{label}.read-name").read_bytes(),
            (self.work / f"{label}.qualified-name").read_bytes(),
            (self.work / f"{label}.public.yaml").read_bytes(),
        )

    def transient_handles(self) -> set[str]:
        result = self.run("tpm2_getcap", "handles-transient")
        return set(re.findall(r"0x[0-9a-fA-F]{8}", result.stdout))


class SwtpmPersistentHandleCommandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        missing = [tool for tool in TOOLS if shutil.which(tool) is None]
        if missing:
            message = f"swtpm command integration dependencies unavailable: {', '.join(missing)}"
            if os.environ.get("REQUIRE_SWTPM") == "1":
                raise RuntimeError(message)
            raise unittest.SkipTest(message)

    def test_startup_flushes_transient_handles_but_persistent_key_remains_and_name_matches(self) -> None:
        with SwtpmSession() as tpm:
            tpm.create_primary()
            loaded_name = tpm.create_and_persist_key("k1")
            before = tpm.transient_handles()
            self.assertTrue(before, "expected primary/key transient contexts before TPM2_Startup")
            tpm.run("tpm2_shutdown", "-c")
            # Exercise a real simulator-process restart while preserving its TPM state directory.
            tpm.stop_server()
            tpm.start_server()
            tpm.run("tpm2_startup", "-c")
            after = tpm.transient_handles()
            self.assertEqual(after, set(), f"transient handles survived Startup: {sorted(after)}")
            actual_name, qualified_name, public = tpm.read_public("after-startup")
            self.assertEqual(actual_name, loaded_name,
                             "TPM2_ReadPublic Name differs from the TPM2_Load Name")
            self.assertTrue(qualified_name, "TPM2_ReadPublic returned an empty Qualified Name")
            self.assertTrue(public, "TPM2_ReadPublic returned an empty public area")

    def test_evicted_persistent_handle_can_be_reused_but_name_changes(self) -> None:
        with SwtpmSession() as tpm:
            tpm.create_primary()
            first_loaded_name = tpm.create_and_persist_key("k1")
            first_name, first_qname, _ = tpm.read_public("k1")
            self.assertEqual(first_name, first_loaded_name)
            tpm.run("tpm2_evictcontrol", "-C", "o", "-c", PERSISTENT_HANDLE)
            tpm.run("tpm2_flushcontext", "-t")
            second_loaded_name = tpm.create_and_persist_key("k2")
            second_name, second_qname, _ = tpm.read_public("k2")
            self.assertEqual(second_name, second_loaded_name)
            self.assertNotEqual(first_name, second_name,
                                "new object unexpectedly reused the old TPM Name")
            self.assertNotEqual(first_qname, second_qname,
                                "new object unexpectedly reused the old Qualified Name")

    def test_occupied_persistent_handle_is_not_overwritten_by_another_object(self) -> None:
        with SwtpmSession() as tpm:
            tpm.create_primary()
            first_loaded_name = tpm.create_and_persist_key("k1")
            tpm.run("tpm2_flushcontext", "-t")
            tpm.run(
                "tpm2_create", "-C", PARENT_HANDLE, "-G", "hmac",
                "-g", "sha256", "-a",
                "fixedtpm|fixedparent|sensitivedataorigin|userwithauth|sign",
                "-u", "k2.pub", "-r", "k2.priv"
            )
            tpm.run(
                "tpm2_load", "-C", PARENT_HANDLE, "-u", "k2.pub",
                "-r", "k2.priv", "-c", "k2.ctx", "-n", "k2.loaded-name"
            )
            collision = tpm.run(
                "tpm2_evictcontrol", "-C", "o", "-c", "k2.ctx",
                PERSISTENT_HANDLE, expected=False
            )
            self.assertNotEqual(collision.returncode, 0,
                                "TPM unexpectedly allowed persistent handle overwrite")
            actual_name, _, _ = tpm.read_public("after-collision")
            self.assertEqual(actual_name, first_loaded_name,
                             "failed EvictControl changed the persistent handle occupant")


if __name__ == "__main__":
    unittest.main(verbosity=2)
