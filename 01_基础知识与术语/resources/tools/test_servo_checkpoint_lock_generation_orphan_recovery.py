#!/usr/bin/env python3
"""Conservative recovery of uncommitted lock-generation registry orphans."""
from __future__ import annotations
import ctypes, errno, fcntl, json, os, select, signal, stat, subprocess, sys, tempfile, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_servo_checkpoint_lock_generation_registry import R, G, L, validate, read_registry, create_gen, seal, temp_registry, verify, bootstrap

LIBC = ctypes.CDLL(None, use_errno=True)
RENAMEAT2 = getattr(LIBC, "renameat2", None)
if RENAMEAT2 is not None:
    RENAMEAT2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    RENAMEAT2.restype = ctypes.c_int
RENAME_NOREPLACE = 1
QNAME = "lock-generation-orphan-quarantine"
MAX_REGISTRY_BYTES = 1024 * 1024
C = getattr(os, "O_CLOEXEC", 0)
N = getattr(os, "O_NOFOLLOW", 0)
D = getattr(os, "O_DIRECTORY", 0)

def _oserror(path: str) -> OSError:
    value = ctypes.get_errno()
    return OSError(value, os.strerror(value), path)

def rename_noreplace(oldfd: int, old: str, newfd: int, new: str) -> None:
    if RENAMEAT2 is None:
        raise unittest.SkipTest("libc does not expose renameat2")
    ctypes.set_errno(0)
    rc = RENAMEAT2(oldfd, os.fsencode(old), newfd, os.fsencode(new), RENAME_NOREPLACE)
    if rc != 0:
        exc = _oserror(new)
        if exc.errno in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP, errno.ENOTSUP):
            raise unittest.SkipTest(f"RENAME_NOREPLACE unsupported: {exc}")
        raise exc

def _read_fd_limited(fd: int) -> bytes:
    chunks, total = [], 0
    while True:
        part = os.read(fd, 65536)
        if not part:
            return b"".join(chunks)
        total += len(part)
        if total > MAX_REGISTRY_BYTES:
            raise ValueError("registry snapshot exceeds size limit")
        chunks.append(part)

def read_snapshot_at(dirfd: int, name: str) -> tuple[dict, os.stat_result]:
    fd = os.open(name, os.O_RDONLY | N | C, dir_fd=dirfd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
            raise ValueError("prepared registry must be an owned regular file")
        if stat.S_IMODE(st.st_mode) != 0o600 or st.st_nlink != 1:
            raise ValueError("prepared registry mode/link count mismatch")
        raw = _read_fd_limited(fd)
        obj = validate(json.loads(raw))
        canonical = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
        if raw != canonical:
            raise ValueError("prepared registry is not canonical JSON")
        return obj, st
    finally:
        os.close(fd)

def verify_prepared_generation(rootfd: int, row: dict) -> None:
    verify(rootfd, row)
    dfd = os.open(row["directory"], os.O_RDONLY | D | N | C, dir_fd=rootfd)
    try:
        dst = os.fstat(dfd)
        if dst.st_uid != os.getuid() or stat.S_IMODE(dst.st_mode) != 0o700:
            raise ValueError("generation directory owner/mode mismatch")
        lfd = os.open(L, os.O_RDWR | N | C, dir_fd=dfd)
        try:
            lst = os.fstat(lfd)
            if lst.st_uid != os.getuid() or stat.S_IMODE(lst.st_mode) != 0o600 or lst.st_nlink != 1:
                raise ValueError("generation sidecar owner/mode/link count mismatch")
            expected = f"generation={row['generation']}\n".encode()
            if os.pread(lfd, 4096, 0) != expected:
                raise ValueError("generation sidecar content mismatch")
            try:
                fcntl.flock(lfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError("generation sidecar lock busy")
            finally:
                try:
                    fcntl.flock(lfd, fcntl.LOCK_UN)
                except OSError:
                    pass
        finally:
            os.close(lfd)
    finally:
        os.close(dfd)

def expected_next_snapshot(current: dict, candidate: dict) -> dict:
    next_generation = current["active_generation"] + 1
    if candidate["version"] != current["version"]:
        raise ValueError("registry version changed")
    if candidate["revision"] != current["revision"] + 1:
        raise ValueError("prepared snapshot revision is not exactly next")
    if (candidate["guard_dev"], candidate["guard_ino"]) != (current["guard_dev"], current["guard_ino"]):
        raise ValueError("prepared snapshot guard identity mismatch")
    if candidate["active_generation"] != next_generation:
        raise ValueError("prepared snapshot does not advance active generation by one")
    expected_rows = [
        dict(row, state="retained" if row["state"] == "active" else row["state"])
        for row in current["generations"]
    ]
    new_rows = [row for row in candidate["generations"] if row["generation"] == next_generation]
    if len(new_rows) != 1 or new_rows[0]["state"] != "active":
        raise ValueError("prepared snapshot must append exactly one new active generation")
    if candidate["generations"] != expected_rows + new_rows:
        raise ValueError("prepared snapshot does not exactly extend authoritative registry")
    return new_rows[0]

def acquire_namespace_ex(rootfd: int) -> int:
    fd = os.open(G, os.O_RDWR | N | C, dir_fd=rootfd)
    try:
        st = os.fstat(fd)
        current = read_registry(rootfd)
        if (st.st_dev, st.st_ino) != (current["guard_dev"], current["guard_ino"]):
            raise PermissionError("namespace guard identity mismatch")
        fcntl.flock(fd, fcntl.LOCK_EX)
        read_registry(rootfd)
        return fd
    except BaseException:
        os.close(fd)
        raise

def open_quarantine(rootfd: int, expected_identity: tuple[int, int]) -> int:
    qfd = os.open(QNAME, os.O_RDONLY | D | N | C, dir_fd=rootfd)
    st = os.fstat(qfd)
    if not stat.S_ISDIR(st.st_mode) or (st.st_dev, st.st_ino) != expected_identity:
        os.close(qfd)
        raise PermissionError("quarantine directory anchor mismatch")
    if st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) != 0o700:
        os.close(qfd)
        raise PermissionError("quarantine directory owner/mode mismatch")
    return qfd

def move_orphan_pair(rootfd: int, qfd: int, current: dict, temp_name: str,
                     gen_name: str, row: dict, stop_after: str | None = None) -> str:
    qtemp = f"prepared-registry-r{current['revision'] + 1}.json"
    qgen = row["directory"]
    root_names, q_names = set(os.listdir(rootfd)), set(os.listdir(qfd))
    if temp_name in root_names and qtemp not in q_names:
        rename_noreplace(rootfd, temp_name, qfd, qtemp)
        os.fsync(rootfd)
        os.fsync(qfd)
    elif temp_name in root_names and qtemp in q_names:
        return "TEMP_MOVE_COLLISION_PRESERVE"
    elif temp_name not in root_names and qtemp not in q_names:
        return "PREPARED_REGISTRY_MISSING_PRESERVE"
    if stop_after == "temp-moved":
        return "INTERRUPTED_AFTER_TEMP_QUARANTINE"

    root_names, q_names = set(os.listdir(rootfd)), set(os.listdir(qfd))
    if gen_name in root_names and qgen not in q_names:
        rename_noreplace(rootfd, gen_name, qfd, qgen)
        os.fsync(rootfd)
        os.fsync(qfd)
    elif gen_name in root_names and qgen in q_names:
        return "GENERATION_MOVE_COLLISION_PRESERVE"
    if stop_after == "generation-moved":
        return "INTERRUPTED_AFTER_GENERATION_QUARANTINE"

    if qgen in set(os.listdir(qfd)):
        dfd = os.open(qgen, os.O_RDONLY | D | N | C, dir_fd=qfd)
        try:
            dst = os.fstat(dfd)
            if (dst.st_dev, dst.st_ino) != (row["dir_dev"], row["dir_ino"]):
                return "QUARANTINED_GENERATION_IDENTITY_MISMATCH_PRESERVE"
            if dst.st_uid != os.getuid() or stat.S_IMODE(dst.st_mode) != 0o700:
                return "QUARANTINED_GENERATION_MODE_MISMATCH_PRESERVE"
            entries = os.listdir(dfd)
            if entries == [L]:
                lfd = os.open(L, os.O_RDWR | N | C, dir_fd=dfd)
                try:
                    lst = os.fstat(lfd)
                    if (lst.st_dev, lst.st_ino) != (row["lock_dev"], row["lock_ino"]):
                        return "QUARANTINED_SIDECAR_IDENTITY_MISMATCH_PRESERVE"
                    if not stat.S_ISREG(lst.st_mode) or lst.st_uid != os.getuid() or stat.S_IMODE(lst.st_mode) != 0o600 or lst.st_nlink != 1:
                        return "QUARANTINED_SIDECAR_METADATA_MISMATCH_PRESERVE"
                    if os.pread(lfd, 4096, 0) != f"generation={row['generation']}\n".encode():
                        return "QUARANTINED_SIDECAR_CONTENT_MISMATCH_PRESERVE"
                    try:
                        fcntl.flock(lfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        return "GENERATION_LOCK_BUSY_PRESERVE"
                    os.unlink(L, dir_fd=dfd)
                    if stop_after == "sidecar-unlinked":
                        return "INTERRUPTED_AFTER_SIDECAR_UNLINK"
                    os.fsync(dfd)
                finally:
                    try:
                        fcntl.flock(lfd, fcntl.LOCK_UN)
                    except OSError:
                        pass
                    os.close(lfd)
            elif entries == []:
                os.fsync(dfd)
            else:
                return "QUARANTINED_GENERATION_CONTENT_MISMATCH_PRESERVE"
        finally:
            os.close(dfd)
        os.rmdir(qgen, dir_fd=qfd)
        os.fsync(qfd)

    if qtemp in set(os.listdir(qfd)):
        obj, _ = read_snapshot_at(qfd, qtemp)
        if expected_next_snapshot(current, obj) != row:
            return "QUARANTINED_REGISTRY_MISMATCH_PRESERVE"
        os.unlink(qtemp, dir_fd=qfd)
        os.fsync(qfd)
    return "ORPHAN_PAIR_CLEANED"

def recover_one_orphan(rootfd: int, q_anchor: tuple[int, int],
                        stop_after: str | None = None, pause_before_unlock: bool = False) -> str:
    guardfd = acquire_namespace_ex(rootfd)
    try:
        current = read_registry(rootfd)
        qfd = open_quarantine(rootfd, q_anchor)
        try:
            root_names, q_names = set(os.listdir(rootfd)), set(os.listdir(qfd))
            candidates = [("root", n) for n in sorted(root_names) if n.startswith(f".{R}.next-")]
            candidates += [("quarantine", n) for n in sorted(q_names)
                           if n.startswith("prepared-registry-r") and n.endswith(".json")]
            if not candidates:
                return "NO_PREPARED_ORPHAN"
            if len(candidates) != 1:
                return "AMBIGUOUS_PREPARED_ORPHANS_PRESERVE"
            location, temp_name = candidates[0]
            sourcefd = rootfd if location == "root" else qfd
            try:
                candidate, _ = read_snapshot_at(sourcefd, temp_name)
                row = expected_next_snapshot(current, candidate)
            except (ValueError, json.JSONDecodeError, OSError):
                return "PRESERVE_INVALID_PREPARED_REGISTRY"
            revision = candidate["revision"]
            expected_temp = f".{R}.next-{revision}"
            if location == "root" and temp_name != expected_temp:
                return "TEMP_NAME_REVISION_MISMATCH_PRESERVE"
            if location == "quarantine" and temp_name != f"prepared-registry-r{revision}.json":
                return "QUARANTINE_TEMP_NAME_REVISION_MISMATCH_PRESERVE"
            gen_in_root, gen_in_q = row["directory"] in root_names, row["directory"] in q_names
            if gen_in_root and gen_in_q:
                return "AMBIGUOUS_GENERATION_LOCATIONS_PRESERVE"
            if not gen_in_root and not gen_in_q:
                return "ORPHAN_GENERATION_MISSING_PRESERVE"
            if gen_in_root:
                try:
                    verify_prepared_generation(rootfd, row)
                except RuntimeError:
                    return "GENERATION_LOCK_BUSY_PRESERVE"
                except (ValueError, PermissionError, OSError):
                    return "PRESERVE_GENERATION_IDENTITY_OR_CONTENT_MISMATCH"
            else:
                dfd = os.open(row["directory"], os.O_RDONLY | D | N | C, dir_fd=qfd)
                try:
                    if (os.fstat(dfd).st_dev, os.fstat(dfd).st_ino) != (row["dir_dev"], row["dir_ino"]):
                        return "QUARANTINED_GENERATION_IDENTITY_MISMATCH_PRESERVE"
                finally:
                    os.close(dfd)
            result = move_orphan_pair(rootfd, qfd, current, temp_name, row["directory"], row,
                                      stop_after=stop_after)
            if pause_before_unlock and result.startswith("INTERRUPTED_"):
                print(json.dumps({"result": result}), flush=True)
                while True:
                    time.sleep(60)
            return result
        finally:
            os.close(qfd)
    finally:
        fcntl.flock(guardfd, fcntl.LOCK_UN)
        os.close(guardfd)

class LockGenerationOrphanRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux") or RENAMEAT2 is None:
            raise unittest.SkipTest("Linux renameat2 required")

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="servo-registry-orphan-")
        self.addCleanup(self.tmp.cleanup)
        self.root = os.open(self.tmp.name, os.O_RDONLY | D | C)
        self.addCleanup(os.close, self.root)
        bootstrap(self.root)
        os.mkdir(QNAME, 0o700, dir_fd=self.root)
        self.qfd = os.open(QNAME, os.O_RDONLY | D | N | C, dir_fd=self.root)
        self.addCleanup(os.close, self.qfd)
        qst = os.fstat(self.qfd)
        self.q_anchor = (qst.st_dev, qst.st_ino)

    def kill_recovery_worker_at(self, phase: str, expected_result: str) -> None:
        command = [sys.executable, os.path.abspath(__file__), "--recover-stop",
                   self.tmp.name, str(self.q_anchor[0]), str(self.q_anchor[1]), phase]
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, close_fds=True)
        try:
            ready, _, _ = select.select([proc.stdout], [], [], 10.0)
            self.assertTrue(ready, "recovery worker did not reach injected intermediate state")
            line = proc.stdout.readline()
            self.assertTrue(line)
            self.assertEqual(json.loads(line)["result"], expected_result)
            self.assertIsNone(proc.poll(), "worker must still hold the namespace LOCK_EX")
            proc.send_signal(signal.SIGKILL)
            self.assertEqual(proc.wait(timeout=5), -signal.SIGKILL)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            for stream in (proc.stdout, proc.stderr):
                if stream is not None and not stream.closed:
                    stream.close()

    def make_orphan_pair(self, extra: bool = False) -> tuple[str, str]:
        current = read_registry(self.root)
        row = create_gen(self.root, current["active_generation"] + 1)
        if extra:
            dfd = os.open(row["directory"], os.O_RDONLY | D | C, dir_fd=self.root)
            try:
                fd = os.open("unexpected.bin", os.O_CREAT | os.O_EXCL | os.O_WRONLY | C, 0o600, dir_fd=dfd)
                os.write(fd, b"preserve this unknown file")
                os.fsync(fd)
                os.close(fd)
                os.fsync(dfd)
            finally:
                os.close(dfd)
        rows = [dict(x, state="retained" if x["state"] == "active" else x["state"])
                for x in current["generations"]] + [row]
        candidate = seal({"version": current["version"], "revision": current["revision"] + 1,
                          "guard_dev": current["guard_dev"], "guard_ino": current["guard_ino"],
                          "active_generation": current["active_generation"] + 1, "generations": rows})
        temp_name = temp_registry(self.root, candidate)
        os.fsync(self.root)
        return temp_name, row["directory"]

    def test_valid_uncommitted_pair_is_quarantined_then_safely_deleted(self) -> None:
        temp_name, gen_name = self.make_orphan_pair()
        self.assertEqual(recover_one_orphan(self.root, self.q_anchor), "ORPHAN_PAIR_CLEANED")
        current = read_registry(self.root)
        self.assertEqual((current["revision"], current["active_generation"]), (1, 1))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, temp_name)))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, gen_name)))
        self.assertEqual(os.listdir(self.qfd), [])

    def test_sigkill_after_registry_temp_quarantine_is_idempotently_resumed(self) -> None:
        _, gen_name = self.make_orphan_pair()
        self.kill_recovery_worker_at("temp-moved", "INTERRUPTED_AFTER_TEMP_QUARANTINE")
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, gen_name)))
        self.assertTrue(any(n.startswith("prepared-registry-r2") for n in os.listdir(self.qfd)))
        self.assertEqual(recover_one_orphan(self.root, self.q_anchor), "ORPHAN_PAIR_CLEANED")
        self.assertEqual(os.listdir(self.qfd), [])

    def test_sigkill_after_generation_quarantine_is_idempotently_resumed(self) -> None:
        self.make_orphan_pair()
        self.kill_recovery_worker_at("generation-moved", "INTERRUPTED_AFTER_GENERATION_QUARANTINE")
        self.assertEqual(recover_one_orphan(self.root, self.q_anchor), "ORPHAN_PAIR_CLEANED")
        self.assertEqual(os.listdir(self.qfd), [])

    def test_sigkill_after_sidecar_unlink_is_idempotently_resumed(self) -> None:
        self.make_orphan_pair()
        self.kill_recovery_worker_at("sidecar-unlinked", "INTERRUPTED_AFTER_SIDECAR_UNLINK")
        gen = os.path.join(self.tmp.name, QNAME, "lock-generation-00000002")
        self.assertTrue(os.path.isdir(gen))
        self.assertEqual(os.listdir(gen), [])
        self.assertEqual(recover_one_orphan(self.root, self.q_anchor), "ORPHAN_PAIR_CLEANED")
        self.assertEqual(os.listdir(self.qfd), [])

    def test_generation_with_unexpected_content_is_quarantined_and_preserved(self) -> None:
        _, gen_name = self.make_orphan_pair(extra=True)
        result = recover_one_orphan(self.root, self.q_anchor)
        self.assertEqual(result, "QUARANTINED_GENERATION_CONTENT_MISMATCH_PRESERVE")
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, QNAME, gen_name)))
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, QNAME, gen_name, "unexpected.bin")))
        self.assertTrue(any(n.startswith("prepared-registry-r2") for n in os.listdir(self.qfd)))

    def test_corrupt_or_unrelated_temp_registry_is_preserved(self) -> None:
        temp_name, gen_name = self.make_orphan_pair()
        fd = os.open(temp_name, os.O_WRONLY | os.O_TRUNC, dir_fd=self.root)
        try:
            os.write(fd, b'{"broken":true}')
            os.fsync(fd)
        finally:
            os.close(fd)
        result = recover_one_orphan(self.root, self.q_anchor)
        self.assertEqual(result, "PRESERVE_INVALID_PREPARED_REGISTRY")
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, temp_name)))
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, gen_name)))

    def test_unregistered_generation_without_matching_temp_is_never_swept(self) -> None:
        current = read_registry(self.root)
        row = create_gen(self.root, current["active_generation"] + 1)
        self.assertEqual(recover_one_orphan(self.root, self.q_anchor), "NO_PREPARED_ORPHAN")
        self.assertTrue(os.path.isdir(os.path.join(self.tmp.name, row["directory"])))

    def test_generation_sidecar_busy_prevents_quarantine(self) -> None:
        _, gen_name = self.make_orphan_pair()
        dfd = os.open(gen_name, os.O_RDONLY | D, dir_fd=self.root)
        try:
            lfd = os.open(L, os.O_RDWR, dir_fd=dfd)
            fcntl.flock(lfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                result = recover_one_orphan(self.root, self.q_anchor)
                self.assertEqual(result, "GENERATION_LOCK_BUSY_PRESERVE")
                self.assertTrue(os.path.exists(os.path.join(self.tmp.name, gen_name)))
                self.assertEqual(os.listdir(self.qfd), [])
            finally:
                fcntl.flock(lfd, fcntl.LOCK_UN)
                os.close(lfd)
        finally:
            os.close(dfd)

    def test_quarantine_anchor_replacement_is_rejected(self) -> None:
        temp_name, gen_name = self.make_orphan_pair()
        os.rename(QNAME, "quarantine-original", src_dir_fd=self.root, dst_dir_fd=self.root)
        os.mkdir(QNAME, 0o700, dir_fd=self.root)
        with self.assertRaises(PermissionError):
            recover_one_orphan(self.root, self.q_anchor)
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, temp_name)))
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, gen_name)))

if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "--recover-stop":
        rootfd = os.open(sys.argv[2], os.O_RDONLY | D | C)
        try:
            recover_one_orphan(rootfd, (int(sys.argv[3]), int(sys.argv[4])),
                               stop_after=sys.argv[5], pause_before_unlock=True)
        finally:
            os.close(rootfd)
    else:
        unittest.main(verbosity=2)
