#!/usr/bin/env python3
"""Command-level TPM NV counter witness tests using isolated swtpm state."""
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

COUNTER_INDEX = "0x01500042"
ORDINARY_INDEX = "0x01500043"
INDEX_AUTH = "nv-witness-test-auth"
TOOLS = (
    "swtpm", "tpm2_startup", "tpm2_shutdown", "tpm2_nvdefine",
    "tpm2_nvincrement", "tpm2_nvread", "tpm2_nvreadpublic",
    "tpm2_nvwrite", "tpm2_nvundefine",
)


class SwtpmNVSession:
    def __init__(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-swtpm-nv-witness-")
        self.root = Path(self.temp.name)
        self.state = self.root / "state"
        self.state.mkdir()
        self.sock = self.root / "tpm.sock"
        self.ctrl = Path(str(self.sock) + ".ctrl")
        self.work = self.root / "work"
        self.work.mkdir()
        self.env = os.environ.copy()
        self.env["TPM2TOOLS_TCTI"] = f"swtpm:path={self.sock}"
        self.proc: subprocess.Popen[bytes] | None = None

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

    def __enter__(self) -> "SwtpmNVSession":
        self.start_server()
        self.run("tpm2_startup", "-c")
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            if self.proc is not None and self.proc.poll() is None:
                self.run("tpm2_shutdown", "-c", expected=False)
        finally:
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

    def define_counter(self, index: str = COUNTER_INDEX, auth: str = INDEX_AUTH) -> None:
        self.run(
            "tpm2_nvdefine", "-C", "o", "-s", "8",
            "-a", "ownerread|authread|authwrite|nt=counter",
            "-p", auth, index
        )

    def increment(self, index: str = COUNTER_INDEX, auth: str = INDEX_AUTH,
                  expected: bool = True) -> subprocess.CompletedProcess[str]:
        return self.run(
            "tpm2_nvincrement", "-C", index, "-P", auth, index, expected=expected
        )

    def read_bytes(self, index: str, auth: str, name: str) -> bytes:
        output = self.work / name
        self.run(
            "tpm2_nvread", "-C", index, "-P", auth,
            "-s", "8", "-o", str(output), index
        )
        data = output.read_bytes()
        if len(data) != 8:
            raise AssertionError(f"NV index {index} returned {len(data)} bytes, expected 8")
        return data

    def read_counter(self, index: str = COUNTER_INDEX, auth: str = INDEX_AUTH,
                     name: str = "counter.bin") -> int:
        return int.from_bytes(self.read_bytes(index, auth, name), "big", signed=False)

    def nv_public_text(self) -> str:
        return self.run("tpm2_nvreadpublic").stdout

    def shutdown_and_restart(self) -> None:
        self.run("tpm2_shutdown", "-c")
        self.stop_server()
        self.start_server()
        self.run("tpm2_startup", "-c")


class SwtpmNVRevisionWitnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        missing = [tool for tool in TOOLS if shutil.which(tool) is None]
        if missing:
            message = f"swtpm NV command dependencies unavailable: {', '.join(missing)}"
            if os.environ.get("REQUIRE_SWTPM") == "1":
                raise RuntimeError(message)
            raise unittest.SkipTest(message)

    def test_counter_definition_is_eight_bytes_nt_counter_and_not_orderly(self) -> None:
        with SwtpmNVSession() as tpm:
            tpm.define_counter()
            text = tpm.nv_public_text()
            lower = text.lower()
            display_handle = f"0x{int(COUNTER_INDEX, 16):x}".lower()
            self.assertTrue(
                COUNTER_INDEX.lower() in lower or display_handle in lower,
                "nvreadpublic did not list the counter index"
            )
            attrs_lines = [
                line.lower() for line in text.splitlines()
                if "friendly:" in line and ("nt=" in line or "counter" in line)
            ]
            attrs = " ".join(attrs_lines)
            self.assertTrue("nt=counter" in attrs or "nt=0x1" in attrs,
                            f"NV public attributes do not show counter type: {text}")
            self.assertNotRegex(attrs, r"\borderly\b",
                                "revision witness must not set TPMA_NV_ORDERLY")
            handle_block = re.search(
                rf"(?ms)^\s*{re.escape(display_handle)}:\s*(.*?)(?=^\s*0x[0-9a-fA-F]+:|\Z)",
                text
            )
            self.assertIsNotNone(handle_block, f"no metadata block for {COUNTER_INDEX}: {text}")
            self.assertRegex(handle_block.group(1), r"(?im)^\s*size:\s*8\s*$")

    def test_each_successful_increment_advances_exactly_one(self) -> None:
        with SwtpmNVSession() as tpm:
            tpm.define_counter()
            tpm.increment()
            first = tpm.read_counter(name="after-first.bin")
            tpm.increment()
            second = tpm.read_counter(name="after-second.bin")
            tpm.increment()
            third = tpm.read_counter(name="after-third.bin")
            self.assertEqual(second, first + 1)
            self.assertEqual(third, second + 1)

    def test_wrong_index_auth_fails_without_advancing_counter(self) -> None:
        with SwtpmNVSession() as tpm:
            tpm.define_counter()
            tpm.increment()
            before = tpm.read_counter(name="before-bad-auth.bin")
            failure = tpm.increment(auth="wrong-index-auth", expected=False)
            self.assertNotEqual(failure.returncode, 0)
            after = tpm.read_counter(name="after-bad-auth.bin")
            self.assertEqual(after, before)

    def test_increment_rejects_ordinary_nv_index_and_preserves_payload(self) -> None:
        with SwtpmNVSession() as tpm:
            auth = "ordinary-index-auth"
            payload = b"01234567"
            tpm.run(
                "tpm2_nvdefine", "-C", "o", "-s", "8",
                "-a", "ownerread|ownerwrite|authread|authwrite|nt=ordinary",
                "-p", auth, ORDINARY_INDEX
            )
            source = tpm.work / "ordinary.bin"
            source.write_bytes(payload)
            tpm.run(
                "tpm2_nvwrite", "-C", ORDINARY_INDEX, "-P", auth,
                "-i", str(source), ORDINARY_INDEX
            )
            failure = tpm.increment(index=ORDINARY_INDEX, auth=auth, expected=False)
            self.assertNotEqual(failure.returncode, 0)
            result = tpm.read_bytes(ORDINARY_INDEX, auth, "ordinary-after-failed-increment.bin")
            self.assertEqual(result, payload)

    def test_counter_value_survives_orderly_shutdown_and_simulator_process_restart(self) -> None:
        with SwtpmNVSession() as tpm:
            tpm.define_counter()
            for _ in range(3):
                tpm.increment()
            before = tpm.read_counter(name="before-restart.bin")
            tpm.shutdown_and_restart()
            after = tpm.read_counter(name="after-restart.bin")
            self.assertEqual(after, before)

    def test_undefine_and_redefine_do_not_reuse_historical_counter_value(self) -> None:
        with SwtpmNVSession() as tpm:
            tpm.define_counter()
            for _ in range(4):
                tpm.increment()
            historical_max = tpm.read_counter(name="before-undefine.bin")
            tpm.run("tpm2_nvundefine", "-C", "o", COUNTER_INDEX)
            tpm.define_counter()
            tpm.increment()
            recreated = tpm.read_counter(name="after-redefine.bin")
            self.assertGreater(
                recreated, historical_max,
                "TPM NV counter value moved backwards after undefine/redefine"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
