#!/usr/bin/env python3
"""Crash/response-ambiguity recovery tests for a TPM NV counter witness using swtpm."""
from __future__ import annotations

import hashlib
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import tempfile
import unittest
from pathlib import Path
from typing import Any

from test_servo_checkpoint_lock_generation_tpm_nv_counter_witness import (
    COUNTER_INDEX, INDEX_AUTH, SwtpmNVSession, TOOLS as BASE_TOOLS,
)

TOOLS = tuple(BASE_TOOLS) + ("python3",)
JOURNAL_NAME = "counter-operation.json"
REGISTRY_NAME = "registry.json"


class RecoveryError(RuntimeError):
    """Fail-closed recovery error."""


class AmbiguousNotAdvanced(RecoveryError):
    """A dispatch may have happened; counter readback does not prove completion."""


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def fsync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_json_durable(path: Path, value: Any) -> None:
    """Atomic same-directory replacement followed by parent-directory fsync."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp",
                                     dir=path.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(canonical_json(value) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, path)
        fsync_directory(path.parent)
    finally:
        try:
            temp_path.unlink()
        except FileNotFoundError:
            pass


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise RecoveryError(f"{path.name} must contain a JSON object")
    return value


class NVWitnessTransaction:
    """Test-only protocol model; callers must serialize all writers externally."""

    def __init__(self, root: Path, tpm: SwtpmNVSession) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.tpm = tpm
        self.journal_path = self.root / JOURNAL_NAME
        self.registry_path = self.root / REGISTRY_NAME

    def prepare(self, operation_id: str) -> dict[str, Any]:
        if not operation_id or self.journal_path.exists():
            raise RecoveryError("operation ID must be non-empty and journal must be absent")
        counter = self.tpm.read_counter(name="prepare-counter.bin")
        registry = {"schema": 1, "revision": counter, "last_operation_id": None}
        write_json_durable(self.registry_path, registry)
        intent = {
            "schema": 1,
            "operation_id": operation_id,
            "phase": "prepared",
            "before_counter": counter,
            "after_counter": counter + 1,
            "registry_before_sha256": sha256_json(registry),
        }
        write_json_durable(self.journal_path, intent)
        return intent

    def mark_dispatching(self) -> dict[str, Any]:
        intent = read_json(self.journal_path)
        if intent.get("phase") != "prepared":
            raise RecoveryError("only a prepared intent may enter dispatching")
        intent["phase"] = "dispatching"
        write_json_durable(self.journal_path, intent)
        return intent

    @staticmethod
    def check_before_registry(registry: dict[str, Any],
                              intent: dict[str, Any]) -> None:
        if registry.get("revision") != intent["before_counter"]:
            raise RecoveryError("registry is not at the intent's before revision")
        if sha256_json(registry) != intent["registry_before_sha256"]:
            raise RecoveryError("pre-operation registry snapshot does not match intent")

    def recover(self) -> dict[str, Any]:
        intent = read_json(self.journal_path)
        required = {
            "schema", "operation_id", "phase", "before_counter",
            "after_counter", "registry_before_sha256",
        }
        if set(intent) != required or intent.get("schema") != 1:
            raise RecoveryError("journal schema/fields are invalid")
        before, after = intent["before_counter"], intent["after_counter"]
        if type(before) is not int or type(after) is not int or after != before + 1:
            raise RecoveryError("journal counter interval is invalid")

        phase = intent["phase"]
        counter = self.tpm.read_counter(name="recovery-counter.bin")
        registry = read_json(self.registry_path)

        if phase == "prepared":
            # The protocol persists dispatching before it sends the TPM command.
            # Therefore a still-prepared intent proves this operation was not sent.
            self.check_before_registry(registry, intent)
            if counter != before:
                raise RecoveryError("counter changed before this intent was dispatched")
            intent["phase"] = "dispatching"
            write_json_durable(self.journal_path, intent)
            self.tpm.increment()
            counter = self.tpm.read_counter(name="after-recovery-increment.bin")
            if counter != after:
                raise RecoveryError(f"increment readback {counter} != expected {after}")
            intent["phase"] = "witness_advanced"
            write_json_durable(self.journal_path, intent)
            phase = "witness_advanced"

        elif phase == "dispatching":
            self.check_before_registry(registry, intent)
            if counter == before:
                raise AmbiguousNotAdvanced(
                    "counter remains at before; dispatch outcome is unresolved; "
                    "automatic TPM2_NV_Increment retry is forbidden"
                )
            if counter != after:
                raise RecoveryError(
                    f"counter {counter} is neither before {before} nor expected after {after}"
                )
            intent["phase"] = "witness_advanced"
            write_json_durable(self.journal_path, intent)
            phase = "witness_advanced"

        elif phase in ("witness_advanced", "completed"):
            if counter != after:
                raise RecoveryError(
                    f"journal phase {phase} requires counter {after}, found {counter}"
                )
        else:
            raise RecoveryError(f"unknown journal phase: {phase!r}")

        target = {
            "schema": 1,
            "revision": after,
            "last_operation_id": intent["operation_id"],
        }
        registry = read_json(self.registry_path)
        if registry.get("revision") == before:
            if phase != "witness_advanced":
                raise RecoveryError("registry cannot publish before witness confirmation")
            self.check_before_registry(registry, intent)
            write_json_durable(self.registry_path, target)
        elif registry != target:
            raise RecoveryError("registry revision/operation identity conflicts with intent")

        if intent["phase"] != "completed":
            intent["phase"] = "completed"
            write_json_durable(self.journal_path, intent)
        return read_json(self.registry_path)


class SwtpmResponseDropProxy:
    """Forward one UnixIO TPM command and discard its complete TPM response."""

    TPM_CC_NV_INCREMENT = 0x00000134

    def __init__(self, backend_path: Path, *, hold_target_command: bool = False) -> None:
        self.backend_path = str(backend_path)
        self.hold_target_command = hold_target_command
        self.target_command_captured = threading.Event()
        self.forward_target_command = threading.Event()
        if not hold_target_command:
            self.forward_target_command.set()
        self.temp = tempfile.TemporaryDirectory(prefix="servo-swtpm-drop-proxy-")
        self.path = Path(self.temp.name) / "proxy.sock"
        # TCTI uses path + ".ctrl" for swtpm lifecycle/locality commands.
        # Keep control traffic untouched and proxy only the TPM data channel.
        self.control_path = Path(str(self.path) + ".ctrl")
        self.control_path.symlink_to(self.backend_path + ".ctrl")
        self.listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.listener.bind(str(self.path))
        self.listener.listen(1)
        self.listener.settimeout(15.0)
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.error: BaseException | None = None
        self.command_code: int | None = None
        self.forwarded_command_codes: list[int] = []
        self.response_code: int | None = None
        self.response_size: int | None = None
        self.response_dropped = False
        self.backend_response_complete = False
        self.empty_probe_connections = 0
        self.data_connections_accepted = 0
        self.command_header_received = False
        self.command_body_received = False
        self.backend_connected = False
        self.command_forwarded = False
        self.target_command_forwarded = False
        self.backend_response_header_received = False
        self.backend_response_body_received = False

    @staticmethod
    def recv_exact(stream: socket.socket, size: int) -> bytes:
        chunks = bytearray()
        while len(chunks) < size:
            chunk = stream.recv(size - len(chunks))
            if not chunk:
                raise ConnectionError(
                    f"UnixIO stream ended after {len(chunks)} of {size} required bytes"
                )
            chunks.extend(chunk)
        return bytes(chunks)

    @classmethod
    def packet_size(cls, header: bytes) -> int:
        if len(header) != 10:
            raise ValueError("TPM 2.0 packet header must be exactly 10 bytes")
        size = int.from_bytes(header[2:6], "big")
        if size < 10 or size > 1024 * 1024:
            raise ValueError(f"TPM packet size outside test bounds: {size}")
        return size

    def __enter__(self) -> "SwtpmResponseDropProxy":
        self.thread.start()
        return self

    def allow_target_forward(self) -> None:
        """Release a captured Increment request so it can reach swtpm."""
        self.forward_target_command.set()

    def _serve(self) -> None:
        try:
            while True:
                client, _ = self.listener.accept()
                self.data_connections_accepted += 1
                with client:
                    client.settimeout(10.0)
                    first = client.recv(10)
                    if not first:
                        # tcti-swtpm performs a connect/close sanity probe during
                        # initialization before it opens a command data connection.
                        self.empty_probe_connections += 1
                        continue
                    request_header = first + self.recv_exact(client, 10 - len(first))
                    self.command_header_received = True
                    request_size = self.packet_size(request_header)
                    request = request_header + self.recv_exact(client, request_size - 10)
                    self.command_body_received = True
                    self.command_code = int.from_bytes(request[6:10], "big")
                    self.forwarded_command_codes.append(self.command_code)
                    if self.command_code == self.TPM_CC_NV_INCREMENT and self.hold_target_command:
                        self.target_command_captured.set()
                        if not self.forward_target_command.wait(timeout=12.0):
                            raise TimeoutError("held TPM2_NV_Increment was not released")

                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as backend:
                        backend.settimeout(10.0)
                        backend.connect(self.backend_path)
                        self.backend_connected = True
                        backend.sendall(request)
                        self.command_forwarded = True
                        if self.command_code == self.TPM_CC_NV_INCREMENT:
                            self.target_command_forwarded = True
                        response_header = self.recv_exact(backend, 10)
                        self.backend_response_header_received = True
                        self.response_size = self.packet_size(response_header)
                        response_body = self.recv_exact(backend, self.response_size - 10)
                        self.backend_response_body_received = True
                        response = response_header + response_body

                    self.response_code = int.from_bytes(response[6:10], "big")
                    self.backend_response_complete = True
                    if self.command_code == self.TPM_CC_NV_INCREMENT:
                        # The simulator returned a complete TPM response, but the
                        # client-facing stream receives EOF instead of those bytes.
                        self.response_dropped = True
                        return
                    # tpm2-tools may issue preparatory TPM commands (for
                    # example GetCapability) before NV_Increment. Preserve normal
                    # request/response behavior and keep accepting until the target
                    # Increment response has been deliberately dropped.
                    client.sendall(response)
        except BaseException as exc:
            self.error = exc

    def wait(self) -> None:
        self.thread.join(timeout=12.0)
        if self.thread.is_alive():
            raise TimeoutError("response-drop proxy thread did not terminate")
        if self.error is not None:
            raise RuntimeError("response-drop data proxy failed") from self.error

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            self.allow_target_forward()
            self.listener.close()
            self.thread.join(timeout=2.0)
        finally:
            self.temp.cleanup()


class SwtpmNVRecoveryAmbiguityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import shutil
        missing = [tool for tool in TOOLS if shutil.which(tool) is None]
        if missing:
            message = f"TPM NV recovery dependencies unavailable: {', '.join(missing)}"
            if os.environ.get("REQUIRE_SWTPM") == "1":
                raise RuntimeError(message)
            raise unittest.SkipTest(message)

    def make_transaction(self, tpm: SwtpmNVSession, root: Path) -> NVWitnessTransaction:
        # Each session starts with an uninitialized NV counter index.
        # swtpm returns TPM_RC_NV_UNINITIALIZED (0x14A) on NV_Read until
        # the counter has been initialized by its first successful increment.
        # This bootstrap increment is outside the application transaction under test.
        tpm.define_counter()
        tpm.increment()
        return NVWitnessTransaction(root, tpm)

    def test_crash_after_durable_prepare_before_dispatch_recovers_once(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            tx = self.make_transaction(tpm, Path(directory))
            intent = tx.prepare("op-before-dispatch")
            self.assertEqual(intent["phase"], "prepared")
            before = tpm.read_counter(name="before-pre-dispatch.bin")
            registry = tx.recover()
            after = tpm.read_counter(name="after-pre-dispatch.bin")
            self.assertEqual(after, before + 1)
            self.assertEqual(registry["revision"], after)
            self.assertEqual(registry["last_operation_id"], "op-before-dispatch")
            self.assertEqual(read_json(tx.journal_path)["phase"], "completed")

    def test_completed_increment_with_application_response_dropped_reconciles(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            tx = self.make_transaction(tpm, Path(directory))
            tx.prepare("op-response-dropped")
            tx.mark_dispatching()
            before = tpm.read_counter(name="before-response-drop.bin")
            result = tpm.increment()
            self.assertEqual(result.returncode, 0)
            # Deliberately discard the success result before writing durable ack.
            registry = tx.recover()
            after = tpm.read_counter(name="after-response-drop-recovery.bin")
            self.assertEqual(after, before + 1, "recovery must not increment twice")
            self.assertEqual(registry["revision"], after)

    def test_sigkill_after_increment_command_returns_reconciles_without_retry(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            tx = self.make_transaction(tpm, Path(directory))
            tx.prepare("op-sigkill-after-response")
            tx.mark_dispatching()
            before = tpm.read_counter(name="before-sigkill.bin")
            command = [
                "tpm2_nvincrement", "-C", COUNTER_INDEX, "-P", INDEX_AUTH,
                COUNTER_INDEX,
            ]
            child_code = (
                "import os, signal, subprocess; "
                f"subprocess.run({command!r}, check=True); "
                "os.kill(os.getpid(), signal.SIGKILL)"
            )
            child = subprocess.run(
                [sys.executable, "-c", child_code],
                cwd=tpm.work, env=tpm.env, capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(child.returncode, -signal.SIGKILL,
                             f"child did not die at failpoint: {child.stderr}")
            self.assertEqual(tpm.read_counter(name="after-child-sigkill.bin"), before + 1)
            registry = tx.recover()
            after = tpm.read_counter(name="after-sigkill-recovery.bin")
            self.assertEqual(after, before + 1, "recovery must not retry a completed increment")
            self.assertEqual(registry["revision"], after)
            self.assertEqual(registry["last_operation_id"], "op-sigkill-after-response")

    def test_dispatching_with_counter_still_before_is_not_automatically_retried(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            tx = self.make_transaction(tpm, Path(directory))
            tx.prepare("op-ambiguous-not-advanced")
            tx.mark_dispatching()
            before = tpm.read_counter(name="before-ambiguous.bin")
            with self.assertRaises(AmbiguousNotAdvanced):
                tx.recover()
            self.assertEqual(tpm.read_counter(name="after-ambiguous.bin"), before)
            self.assertEqual(read_json(tx.journal_path)["phase"], "dispatching")
            self.assertEqual(read_json(tx.registry_path)["revision"], before)

    def test_counter_ahead_of_expected_fails_closed_without_registry_publish(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            tx = self.make_transaction(tpm, Path(directory))
            tx.prepare("op-counter-ahead")
            tx.mark_dispatching()
            before = tpm.read_counter(name="before-ahead.bin")
            tpm.increment()
            tpm.increment()
            with self.assertRaises(RecoveryError):
                tx.recover()
            self.assertEqual(tpm.read_counter(name="after-ahead.bin"), before + 2)
            self.assertEqual(read_json(tx.registry_path)["revision"], before)
            self.assertEqual(read_json(tx.journal_path)["phase"], "dispatching")


    def test_dispatching_before_read_stays_pending_while_captured_increment_is_delayed(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            tx = self.make_transaction(tpm, Path(directory))
            tx.prepare("op-dispatching-delayed-increment")
            tx.mark_dispatching()
            before = tpm.read_counter(name="before-delayed-increment.bin")
            process: subprocess.Popen[str] | None = None

            with SwtpmResponseDropProxy(tpm.sock, hold_target_command=True) as proxy:
                child_env = dict(tpm.env)
                child_env["TPM2TOOLS_TCTI"] = f"swtpm:path={proxy.path}"
                command = [
                    "tpm2_nvincrement", "-C", COUNTER_INDEX, "-P", INDEX_AUTH,
                    COUNTER_INDEX,
                ]
                try:
                    process = subprocess.Popen(
                        command,
                        cwd=tpm.work,
                        env=child_env,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                    )
                    self.assertTrue(
                        proxy.target_command_captured.wait(timeout=8.0),
                        "proxy did not capture the target increment; "
                        f"commands={proxy.forwarded_command_codes!r}, "
                        f"error={proxy.error!r}",
                    )
                    self.assertEqual(
                        proxy.command_code, SwtpmResponseDropProxy.TPM_CC_NV_INCREMENT
                    )
                    self.assertFalse(
                        proxy.target_command_forwarded,
                        "held TPM2_NV_Increment must not have reached swtpm yet",
                    )

                    # The client has dispatched the command to the intermediary,
                    # but the TPM simulator has not received it. A before-value
                    # readback is not proof that the in-flight request cannot arrive.
                    self.assertEqual(
                        tpm.read_counter(name="while-command-held.bin"), before
                    )
                    with self.assertRaises(AmbiguousNotAdvanced):
                        tx.recover()
                    self.assertEqual(
                        tpm.read_counter(name="after-pending-recovery.bin"), before
                    )
                    self.assertEqual(read_json(tx.journal_path)["phase"], "dispatching")
                    self.assertEqual(read_json(tx.registry_path)["revision"], before)

                    proxy.allow_target_forward()
                    stdout, stderr = process.communicate(timeout=12.0)
                    self.assertNotEqual(
                        process.returncode, 0,
                        "client should observe the intentionally discarded TPM response; "
                        f"stdout={stdout!r}, stderr={stderr!r}",
                    )
                    proxy.wait()
                finally:
                    proxy.allow_target_forward()
                    if process is not None and process.poll() is None:
                        process.kill()
                        process.communicate(timeout=3.0)

            self.assertTrue(proxy.backend_response_complete)
            self.assertTrue(proxy.target_command_forwarded)
            self.assertEqual(proxy.response_code, 0)
            self.assertTrue(proxy.response_dropped)
            self.assertEqual(
                proxy.forwarded_command_codes.count(
                    SwtpmResponseDropProxy.TPM_CC_NV_INCREMENT
                ),
                1,
                "the delayed TPM command must be forwarded exactly once",
            )
            after_dispatch = tpm.read_counter(name="after-delayed-command-completes.bin")
            self.assertEqual(after_dispatch, before + 1)
            registry = tx.recover()
            after_recovery = tpm.read_counter(name="after-delayed-recovery.bin")
            self.assertEqual(
                after_recovery, after_dispatch,
                "recovery must reconcile the late success without a second increment",
            )
            self.assertEqual(registry["revision"], after_dispatch)
            self.assertEqual(
                registry["last_operation_id"], "op-dispatching-delayed-increment"
            )
            self.assertEqual(read_json(tx.journal_path)["phase"], "completed")

    def test_two_uncoordinated_writers_on_shared_counter_fail_closed(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            # Define/bootstrap the shared counter once, then give each logical
            # writer its own durable journal and registry snapshot.
            tpm.define_counter()
            tpm.increment()
            tx_a = NVWitnessTransaction(root / "writer-a", tpm)
            tx_b = NVWitnessTransaction(root / "writer-b", tpm)

            intent_a = tx_a.prepare("op-uncoordinated-writer-a")
            intent_b = tx_b.prepare("op-uncoordinated-writer-b")
            before = tpm.read_counter(name="before-uncoordinated-writers.bin")
            self.assertEqual(intent_a["before_counter"], before)
            self.assertEqual(intent_b["before_counter"], before)
            self.assertEqual(intent_a["after_counter"], before + 1)
            self.assertEqual(intent_b["after_counter"], before + 1)

            tx_a.mark_dispatching()
            tx_b.mark_dispatching()

            command = [
                "tpm2_nvincrement", "-C", COUNTER_INDEX, "-P", INDEX_AUTH,
                COUNTER_INDEX,
            ]
            processes: list[subprocess.Popen[str]] = []
            results: list[tuple[str, str]] = []
            try:
                # Two distinct command clients share one NV counter and neither
                # owns a global writer lock. Both commands are actually issued.
                for _ in range(2):
                    processes.append(subprocess.Popen(
                        command,
                        cwd=tpm.work,
                        env=tpm.env,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                    ))
                results = [process.communicate(timeout=20.0) for process in processes]
            finally:
                for process in processes:
                    if process.poll() is None:
                        process.kill()
                        process.communicate(timeout=3.0)

            for process, (stdout, stderr) in zip(processes, results):
                self.assertEqual(
                    process.returncode, 0,
                    f"uncoordinated TPM increment failed: stdout={stdout!r}, stderr={stderr!r}",
                )

            after_both = tpm.read_counter(name="after-two-uncoordinated-writers.bin")
            self.assertEqual(after_both, before + 2)

            # Each journal expects only before+1. The shared raw counter contains
            # two advances and has no operation ID to attribute either advance.
            for tx in (tx_a, tx_b):
                with self.assertRaises(RecoveryError):
                    tx.recover()
                self.assertEqual(
                    tpm.read_counter(name="after-fail-closed-writer-recovery.bin"),
                    before + 2,
                )
                self.assertEqual(read_json(tx.journal_path)["phase"], "dispatching")
                self.assertEqual(read_json(tx.registry_path)["revision"], before)

    def test_global_flock_serializes_full_transactions_across_processes(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock_path = root / "shared-tpm-writer.lock"
            initial = self.make_transaction(tpm, root / "baseline").prepare(
                "op-flock-baseline"
            )["before_counter"]

            worker_code = """
import fcntl
import json
import os
import subprocess
import sys
from pathlib import Path

from test_servo_checkpoint_lock_generation_tpm_nv_counter_recovery import (
    COUNTER_INDEX, INDEX_AUTH, NVWitnessTransaction,
)

lock_path = Path(sys.argv[1])
txn_root = Path(sys.argv[2])
operation_id = sys.argv[3]
work = Path.cwd()
env = os.environ.copy()

class TpmClient:
    def run(self, *args):
        result = subprocess.run(
            list(args), cwd=work, env=env, capture_output=True,
            text=True, timeout=20,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"TPM command failed: {args!r}; "
                f"stdout={result.stdout!r}; stderr={result.stderr!r}"
            )
        return result

    def read_counter(self, name="counter.bin"):
        output = work / name
        self.run(
            "tpm2_nvread", "-C", COUNTER_INDEX, "-P", INDEX_AUTH,
            "-s", "8", "-o", str(output), COUNTER_INDEX,
        )
        data = output.read_bytes()
        if len(data) != 8:
            raise RuntimeError(f"invalid NV counter size: {len(data)}")
        return int.from_bytes(data, "big", signed=False)

    def increment(self):
        return self.run(
            "tpm2_nvincrement", "-C", COUNTER_INDEX, "-P", INDEX_AUTH,
            COUNTER_INDEX,
        )

client = TpmClient()
with lock_path.open("a+b") as lock_stream:
    fcntl.flock(lock_stream.fileno(), fcntl.LOCK_EX)
    tx = NVWitnessTransaction(txn_root, client)
    intent = tx.prepare(operation_id)
    tx.mark_dispatching()
    client.increment()
    registry = tx.recover()
    after = client.read_counter(name=f"{operation_id}-after.bin")
    journal = json.loads(tx.journal_path.read_text(encoding="utf-8"))
    print(json.dumps({
        "operation_id": operation_id,
        "before": intent["before_counter"],
        "after": after,
        "registry": registry,
        "journal_phase": journal["phase"],
    }, sort_keys=True))
    fcntl.flock(lock_stream.fileno(), fcntl.LOCK_UN)
"""
            tools_dir = str(Path(__file__).resolve().parent)
            child_env = dict(tpm.env)
            existing_pythonpath = child_env.get("PYTHONPATH", "")
            child_env["PYTHONPATH"] = (
                tools_dir + os.pathsep + existing_pythonpath
                if existing_pythonpath else tools_dir
            )
            workers = [
                ("op-flock-writer-a", root / "writer-a"),
                ("op-flock-writer-b", root / "writer-b"),
            ]
            processes: list[subprocess.Popen[str]] = []
            results: list[tuple[str, str]] = []
            try:
                for operation_id, txn_root in workers:
                    processes.append(subprocess.Popen(
                        [
                            sys.executable, "-c", worker_code,
                            str(lock_path), str(txn_root), operation_id,
                        ],
                        cwd=tpm.work,
                        env=child_env,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                    ))
                results = [process.communicate(timeout=35.0) for process in processes]
            finally:
                for process in processes:
                    if process.poll() is None:
                        process.kill()
                        process.communicate(timeout=3.0)

            records: list[dict[str, Any]] = []
            for process, (stdout, stderr) in zip(processes, results):
                self.assertEqual(
                    process.returncode, 0,
                    f"serialized writer failed: stdout={stdout!r}, stderr={stderr!r}",
                )
                records.append(json.loads(stdout.strip().splitlines()[-1]))

            self.assertEqual(
                {record["operation_id"] for record in records},
                {"op-flock-writer-a", "op-flock-writer-b"},
            )
            self.assertEqual(
                sorted(record["before"] for record in records),
                [initial, initial + 1],
                "the second writer must observe the first writer's committed counter",
            )
            self.assertEqual(
                sorted(record["after"] for record in records),
                [initial + 1, initial + 2],
            )
            for record in records:
                self.assertEqual(record["registry"]["revision"], record["after"])
                self.assertEqual(
                    record["registry"]["last_operation_id"], record["operation_id"]
                )
                self.assertEqual(record["journal_phase"], "completed")

            final_counter = tpm.read_counter(name="after-serialized-writers.bin")
            self.assertEqual(final_counter, initial + 2)
    def run_flock_crash_worker(
        self,
        tpm: SwtpmNVSession,
        lock_path: Path,
        txn_root: Path,
        operation_id: str,
        marker_path: Path,
        *,
        increment_before_kill: bool,
    ) -> subprocess.CompletedProcess[str]:
        worker_code = """
import fcntl
import os
import subprocess
import sys
from pathlib import Path

from test_servo_checkpoint_lock_generation_tpm_nv_counter_recovery import (
    COUNTER_INDEX, INDEX_AUTH, NVWitnessTransaction,
)

lock_path = Path(sys.argv[1])
txn_root = Path(sys.argv[2])
operation_id = sys.argv[3]
marker_path = Path(sys.argv[4])
increment_before_kill = sys.argv[5] == "1"
work = Path.cwd()
env = os.environ.copy()

class TpmClient:
    def run(self, *args):
        result = subprocess.run(
            list(args), cwd=work, env=env, capture_output=True,
            text=True, timeout=20,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"TPM command failed: {args!r}; "
                f"stdout={result.stdout!r}; stderr={result.stderr!r}"
            )
        return result

    def read_counter(self, name="counter.bin"):
        output = work / name
        self.run(
            "tpm2_nvread", "-C", COUNTER_INDEX, "-P", INDEX_AUTH,
            "-s", "8", "-o", str(output), COUNTER_INDEX,
        )
        data = output.read_bytes()
        if len(data) != 8:
            raise RuntimeError(f"invalid NV counter size: {len(data)}")
        return int.from_bytes(data, "big", signed=False)

    def increment(self):
        return self.run(
            "tpm2_nvincrement", "-C", COUNTER_INDEX, "-P", INDEX_AUTH,
            COUNTER_INDEX,
        )

with lock_path.open("a+b") as lock_stream:
    fcntl.flock(lock_stream.fileno(), fcntl.LOCK_EX)
    client = TpmClient()
    tx = NVWitnessTransaction(txn_root, client)
    tx.prepare(operation_id)
    tx.mark_dispatching()
    if increment_before_kill:
        client.increment()
    with marker_path.open("w", encoding="utf-8") as marker:
        marker.write(
            "increment-complete" if increment_before_kill else "dispatching-before-send"
        )
        marker.flush()
        os.fsync(marker.fileno())
    os.kill(os.getpid(), 9)
"""
        child_env = dict(tpm.env)
        tools_dir = str(Path(__file__).resolve().parent)
        existing_pythonpath = child_env.get("PYTHONPATH", "")
        child_env["PYTHONPATH"] = (
            tools_dir + os.pathsep + existing_pythonpath
            if existing_pythonpath else tools_dir
        )
        process = subprocess.Popen(
            [
                sys.executable, "-c", worker_code,
                str(lock_path), str(txn_root), operation_id, str(marker_path),
                "1" if increment_before_kill else "0",
            ],
            cwd=tpm.work,
            env=child_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            stdout, stderr = process.communicate(timeout=25.0)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=3.0)
        return subprocess.CompletedProcess(
            args=process.args,
            returncode=process.returncode,
            stdout=stdout,
            stderr=stderr,
        )

    def test_flock_released_after_sigkill_before_tpm_dispatch_remains_ambiguous(self) -> None:
        import fcntl

        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tpm.define_counter()
            tpm.increment()
            before = tpm.read_counter(name="before-flock-kill-pre-dispatch.bin")
            lock_path = root / "shared-writer.lock"
            txn_root = root / "writer-killed-before-dispatch"
            marker = root / "writer-before-dispatch.marker"
            tx = NVWitnessTransaction(txn_root, tpm)

            child = self.run_flock_crash_worker(
                tpm, lock_path, txn_root, "op-flock-killed-before-dispatch",
                marker, increment_before_kill=False,
            )
            self.assertEqual(child.returncode, -signal.SIGKILL, child.stderr)
            self.assertEqual(marker.read_text(encoding="utf-8"), "dispatching-before-send")

            # Kernel releases flock when the owning process dies.
            with lock_path.open("a+b") as lock_stream:
                fcntl.flock(
                    lock_stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB
                )
                self.assertEqual(
                    tpm.read_counter(name="after-flock-kill-pre-dispatch.bin"), before
                )
                with self.assertRaises(AmbiguousNotAdvanced):
                    tx.recover()
                self.assertEqual(
                    tpm.read_counter(name="after-pending-flock-recovery.bin"), before
                )
                self.assertEqual(read_json(tx.journal_path)["phase"], "dispatching")
                self.assertEqual(read_json(tx.registry_path)["revision"], before)
                fcntl.flock(lock_stream.fileno(), fcntl.LOCK_UN)

    def test_flock_released_after_sigkill_post_increment_recovers_without_retry(self) -> None:
        import fcntl

        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tpm.define_counter()
            tpm.increment()
            before = tpm.read_counter(name="before-flock-kill-post-increment.bin")
            lock_path = root / "shared-writer.lock"
            txn_root = root / "writer-killed-after-increment"
            marker = root / "writer-after-increment.marker"
            tx = NVWitnessTransaction(txn_root, tpm)

            child = self.run_flock_crash_worker(
                tpm, lock_path, txn_root, "op-flock-killed-after-increment",
                marker, increment_before_kill=True,
            )
            self.assertEqual(child.returncode, -signal.SIGKILL, child.stderr)
            self.assertEqual(marker.read_text(encoding="utf-8"), "increment-complete")
            after_command = tpm.read_counter(
                name="after-flock-kill-post-increment.bin"
            )
            self.assertEqual(after_command, before + 1)
            self.assertEqual(read_json(tx.journal_path)["phase"], "dispatching")

            # A new owner obtains the released lock and reconciles the exact-next
            # witness. Recovery must publish registry without another increment.
            with lock_path.open("a+b") as lock_stream:
                fcntl.flock(
                    lock_stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB
                )
                registry = tx.recover()
                after_recovery = tpm.read_counter(
                    name="after-flock-post-increment-recovery.bin"
                )
                self.assertEqual(after_recovery, after_command)
                self.assertEqual(registry["revision"], after_command)
                self.assertEqual(
                    registry["last_operation_id"], "op-flock-killed-after-increment"
                )
                self.assertEqual(read_json(tx.journal_path)["phase"], "completed")
                fcntl.flock(lock_stream.fileno(), fcntl.LOCK_UN)

    def test_witness_advanced_crash_publishes_registry_without_increment(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            tx = self.make_transaction(tpm, Path(directory))
            tx.prepare("op-witness-advanced-registry-pending")
            tx.mark_dispatching()
            before = tpm.read_counter(name="before-witness-advanced.bin")

            # The TPM operation completes and the witness_advanced journal
            # phase is durably recorded, but registry publication has not begun.
            result = tpm.increment()
            self.assertEqual(result.returncode, 0)
            advanced = tpm.read_counter(name="after-witness-increment.bin")
            self.assertEqual(advanced, before + 1)

            intent = read_json(tx.journal_path)
            intent["phase"] = "witness_advanced"
            write_json_durable(tx.journal_path, intent)
            self.assertEqual(read_json(tx.registry_path)["revision"], before)

            registry = tx.recover()
            final_counter = tpm.read_counter(name="after-witness-advanced-recovery.bin")

            self.assertEqual(final_counter, advanced,
                             "recovery must publish registry without another increment")
            self.assertEqual(registry["revision"], advanced)
            self.assertEqual(
                registry["last_operation_id"],
                "op-witness-advanced-registry-pending",
            )
            self.assertEqual(read_json(tx.journal_path)["phase"], "completed")


    def test_tcti_response_dropped_after_swtpm_executes_increment(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            tx = self.make_transaction(tpm, Path(directory))
            tx.prepare("op-tcti-response-dropped")
            tx.mark_dispatching()
            before = tpm.read_counter(name="before-tcti-response-drop.bin")
            direct_tcti = tpm.env["TPM2TOOLS_TCTI"]

            with SwtpmResponseDropProxy(tpm.sock) as proxy:
                tpm.env["TPM2TOOLS_TCTI"] = f"swtpm:path={proxy.path}"
                try:
                    result = tpm.increment(expected=False)
                except subprocess.TimeoutExpired as exc:
                    stderr = exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else exc.stderr
                    raise AssertionError(
                        "tpm2_nvincrement timed out; proxy diagnostics="
                        f"{{'accepted': {proxy.data_connections_accepted}, "
                        f"'empty_probes': {proxy.empty_probe_connections}, "
                        f"'command_header': {proxy.command_header_received}, "
                        f"'command_body': {proxy.command_body_received}, "
                        f"'command_code': {proxy.command_code}, "
                        f"'backend_connected': {proxy.backend_connected}, "
                        f"'command_forwarded': {proxy.command_forwarded}, "
                        f"'response_header': {proxy.backend_response_header_received}, "
                        f"'response_body': {proxy.backend_response_body_received}, "
                        f"'response_code': {proxy.response_code}, "
                        f"'proxy_error': {proxy.error!r}, 'stderr': {stderr!r}}}"
                    ) from exc
                finally:
                    tpm.env["TPM2TOOLS_TCTI"] = direct_tcti
                proxy.wait()
                # Inspect the temporary control-path symlink before the proxy
                # context manager removes its temporary directory.
                self.assertTrue(proxy.control_path.is_symlink())
                self.assertEqual(
                    proxy.control_path.resolve(),
                    Path(str(tpm.sock) + ".ctrl").resolve(),
                )

            self.assertNotEqual(
                result.returncode, 0,
                "client must observe a transport failure after proxy drops the response",
            )
            self.assertEqual(proxy.empty_probe_connections, 1)
            self.assertEqual(proxy.command_code, SwtpmResponseDropProxy.TPM_CC_NV_INCREMENT)
            self.assertIn(0x0000017A, proxy.forwarded_command_codes,
                          "the preceding GetCapability probe must be transparently relayed")
            self.assertEqual(
                proxy.forwarded_command_codes.count(SwtpmResponseDropProxy.TPM_CC_NV_INCREMENT),
                1,
            )
            self.assertTrue(proxy.backend_response_complete)
            self.assertEqual(proxy.response_code, 0, "swtpm must have completed the command")
            self.assertTrue(proxy.response_dropped)
            self.assertGreaterEqual(proxy.response_size or 0, 10)

            # Query through the direct TCTI after the client-facing response was lost.
            after_drop = tpm.read_counter(name="after-tcti-response-drop.bin")
            self.assertEqual(after_drop, before + 1)
            registry = tx.recover()
            after_recovery = tpm.read_counter(name="after-tcti-recovery.bin")
            self.assertEqual(after_recovery, after_drop,
                             "recovery must not issue a second NV increment")
            self.assertEqual(registry["revision"], after_drop)
            self.assertEqual(registry["last_operation_id"], "op-tcti-response-dropped")
            self.assertEqual(read_json(tx.journal_path)["phase"], "completed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
