#!/usr/bin/env python3
"""Linux SCM_RIGHTS descriptor-transfer and flock open-file-description tests."""

from __future__ import annotations

import array
import fcntl
import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest


CHILD = r"""
import array
import fcntl
import json
import os
import socket
import sys

sock = socket.socket(fileno=int(sys.argv[1]))
mode = sys.argv[2]
if not hasattr(socket, "MSG_CMSG_CLOEXEC"):
    raise RuntimeError("MSG_CMSG_CLOEXEC is unavailable")
msg, ancdata, flags, _ = sock.recvmsg(
    1, socket.CMSG_SPACE(array.array("i").itemsize), socket.MSG_CMSG_CLOEXEC
)
if msg != b"F" or flags & getattr(socket, "MSG_CTRUNC", 0):
    raise RuntimeError("missing or truncated SCM_RIGHTS message")
received = array.array("i")
for level, kind, data in ancdata:
    if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
        usable = len(data) - (len(data) % received.itemsize)
        received.frombytes(data[:usable])
if len(received) != 1:
    raise RuntimeError("expected exactly one received file descriptor")
fd = received[0]
fd_flags = fcntl.fcntl(fd, fcntl.F_GETFD)
if not (fd_flags & fcntl.FD_CLOEXEC):
    raise RuntimeError("MSG_CMSG_CLOEXEC did not set FD_CLOEXEC")

result = {"received_fd_cloexec": True, "received_fd": fd}
try:
    if mode == "directory":
        directory_stat = os.fstat(fd)
        sidecar_fd = os.open("intent.lock", os.O_RDONLY, dir_fd=fd)
        try:
            sidecar_stat = os.fstat(sidecar_fd)
            try:
                fcntl.flock(sidecar_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                lock_state = "blocked_by_parent_holder"
            else:
                lock_state = "unexpectedly_acquired"
                fcntl.flock(sidecar_fd, fcntl.LOCK_UN)
        finally:
            os.close(sidecar_fd)
        result.update({
            "directory_dev": directory_stat.st_dev,
            "directory_ino": directory_stat.st_ino,
            "sidecar_dev": sidecar_stat.st_dev,
            "sidecar_ino": sidecar_stat.st_ino,
            "lock_state": lock_state,
        })
    elif mode == "locked_sidecar":
        sidecar_stat = os.fstat(fd)
        # SCM_RIGHTS duplicates the sender's open file description. This is
        # not a new independent open of the same inode.
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        result.update({
            "sidecar_dev": sidecar_stat.st_dev,
            "sidecar_ino": sidecar_stat.st_ino,
            "lock_state": "receiver_unlocked_shared_open_description",
        })
    else:
        raise RuntimeError("unknown mode")
finally:
    os.close(fd)
    sock.close()
print(json.dumps(result, sort_keys=True))
"""


@unittest.skipUnless(
    sys.platform.startswith("linux")
    and hasattr(socket, "SCM_RIGHTS")
    and hasattr(socket.socket, "sendmsg")
    and hasattr(socket.socket, "recvmsg"),
    "Linux AF_UNIX SCM_RIGHTS is required",
)
class ScmRightsDescriptorSemanticsTests(unittest.TestCase):
    def _receive_in_child(
        self, source_fd: int, mode: str, close_source_after_send: bool = False
    ) -> dict:
        sender, receiver = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        proc = subprocess.Popen(
            [sys.executable, "-c", CHILD, str(receiver.fileno()), mode],
            pass_fds=(receiver.fileno(),),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        receiver.close()
        try:
            sent = sender.sendmsg(
                [b"F"],
                [
                    (
                        socket.SOL_SOCKET,
                        socket.SCM_RIGHTS,
                        array.array("i", [source_fd]),
                    )
                ],
            )
            self.assertEqual(sent, 1)
            if close_source_after_send:
                os.close(source_fd)
        finally:
            sender.close()

        stdout, stderr = proc.communicate(timeout=10)
        self.assertEqual(proc.returncode, 0, msg=f"child stderr={stderr!r}")
        return json.loads(stdout.strip())

    def test_directory_fd_transfer_survives_rename_symlink_redirect_and_sender_close(self):
        with tempfile.TemporaryDirectory(prefix="servo-scm-rights-dirfd-") as root:
            active = os.path.join(root, "active")
            moved = os.path.join(root, "moved")
            decoy = os.path.join(root, "decoy")
            os.mkdir(active)
            os.mkdir(decoy)
            with open(os.path.join(active, "intent.lock"), "wb") as stream:
                stream.write(b"original-directory-sidecar")
            with open(os.path.join(decoy, "intent.lock"), "wb") as stream:
                stream.write(b"decoy-directory-sidecar")

            directory_fd = os.open(active, os.O_RDONLY | os.O_DIRECTORY)
            holder_fd = os.open("intent.lock", os.O_RDONLY, dir_fd=directory_fd)
            fcntl.flock(holder_fd, fcntl.LOCK_EX)
            original_directory = os.fstat(directory_fd)
            original_sidecar = os.fstat(holder_fd)

            os.rename(active, moved)
            os.symlink(decoy, active)

            # Close the sender's directory fd immediately after sendmsg,
            # before the child receives and uses its SCM_RIGHTS copy.
            child = self._receive_in_child(
                directory_fd, "directory", close_source_after_send=True
            )

            self.assertEqual(child["directory_dev"], original_directory.st_dev)
            self.assertEqual(child["directory_ino"], original_directory.st_ino)
            self.assertEqual(child["sidecar_dev"], original_sidecar.st_dev)
            self.assertEqual(child["sidecar_ino"], original_sidecar.st_ino)
            self.assertEqual(child["lock_state"], "blocked_by_parent_holder")
            self.assertTrue(child["received_fd_cloexec"])

            decoy_fd = os.open(os.path.join(active, "intent.lock"), os.O_RDONLY)
            try:
                decoy_stat = os.fstat(decoy_fd)
                self.assertNotEqual(
                    (decoy_stat.st_dev, decoy_stat.st_ino),
                    (original_sidecar.st_dev, original_sidecar.st_ino),
                )
                fcntl.flock(decoy_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(decoy_fd, fcntl.LOCK_UN)
            finally:
                os.close(decoy_fd)
                os.close(holder_fd)

    def test_transferred_locked_sidecar_fd_shares_flock_and_receiver_can_unlock_sender(self):
        with tempfile.TemporaryDirectory(prefix="servo-scm-rights-lockfd-") as root:
            path = os.path.join(root, "intent.lock")
            with open(path, "wb") as stream:
                stream.write(b"lock-object")

            sender_fd = os.open(path, os.O_RDONLY)
            fcntl.flock(sender_fd, fcntl.LOCK_EX)
            sender_stat = os.fstat(sender_fd)
            try:
                child = self._receive_in_child(sender_fd, "locked_sidecar")
                self.assertEqual(child["sidecar_dev"], sender_stat.st_dev)
                self.assertEqual(child["sidecar_ino"], sender_stat.st_ino)
                self.assertEqual(
                    child["lock_state"], "receiver_unlocked_shared_open_description"
                )
                self.assertTrue(child["received_fd_cloexec"])

                # Keep the sender's original descriptor open during this probe.
                # If the receiver had not executed LOCK_UN, the original lock
                # would still exist and this independent open would be blocked.
                independent_fd = os.open(path, os.O_RDONLY)
                try:
                    independent_stat = os.fstat(independent_fd)
                    self.assertEqual(
                        (independent_stat.st_dev, independent_stat.st_ino),
                        (sender_stat.st_dev, sender_stat.st_ino),
                    )
                    fcntl.flock(independent_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    fcntl.flock(independent_fd, fcntl.LOCK_UN)
                finally:
                    os.close(independent_fd)
            finally:
                os.close(sender_fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
