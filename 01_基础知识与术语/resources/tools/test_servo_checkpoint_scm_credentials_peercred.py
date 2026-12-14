#!/usr/bin/env python3
"""Linux AF_UNIX SO_PEERCRED and per-message SCM_CREDENTIALS tests."""

from __future__ import annotations

import array
import fcntl
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import unittest


INHERITED_SENDER = r"""
import array
import json
import os
import socket
import sys

sock = socket.socket(fileno=int(sys.argv[1]))
fd = int(sys.argv[2])
sent = sock.sendmsg(
    [b"H"],
    [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", [fd]))],
)
if sent != 1:
    raise RuntimeError("unexpected short sendmsg")
print(json.dumps({"pid": os.getpid(), "uid": os.getuid(), "gid": os.getgid()}))
sock.close()
"""


CONNECTING_CLIENT = r"""
import socket
import sys

sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
sock.connect(sys.argv[1])
sock.sendall(b"C")
sock.close()
"""


@unittest.skipUnless(
    sys.platform.startswith("linux")
    and all(
        hasattr(socket, name)
        for name in (
            "SO_PEERCRED",
            "SO_PASSCRED",
            "SCM_CREDENTIALS",
            "SCM_RIGHTS",
            "MSG_CMSG_CLOEXEC",
        )
    ),
    "Linux AF_UNIX credentials are required",
)
class UnixCredentialHandoffTests(unittest.TestCase):
    @staticmethod
    def _peercred(sock: socket.socket) -> tuple[int, int, int]:
        raw = sock.getsockopt(
            socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")
        )
        return struct.unpack("3i", raw)

    def test_socketpair_peercred_is_creation_snapshot_but_scm_credentials_identify_sender(self):
        with tempfile.TemporaryDirectory(prefix="servo-unix-cred-pair-") as root:
            path = os.path.join(root, "handoff.fd")
            with open(path, "wb") as stream:
                stream.write(b"descriptor-handoff")
            source_fd = os.open(path, os.O_RDONLY)
            receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                # socketpair() is called by this process; SO_PEERCRED records
                # credentials from socketpair creation, before child exec.
                peercred_snapshot = self._peercred(receiver)
                self.assertEqual(peercred_snapshot[0], os.getpid())
                receiver.setsockopt(socket.SOL_SOCKET, socket.SO_PASSCRED, 1)
                receiver.settimeout(10)

                child = subprocess.Popen(
                    [
                        sys.executable,
                        "-c",
                        INHERITED_SENDER,
                        str(sender.fileno()),
                        str(source_fd),
                    ],
                    pass_fds=(sender.fileno(), source_fd),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                sender.close()

                ancbuf = (
                    socket.CMSG_SPACE(array.array("i").itemsize)
                    + socket.CMSG_SPACE(struct.calcsize("3i"))
                )
                message, ancdata, flags, _ = receiver.recvmsg(
                    1, ancbuf, socket.MSG_CMSG_CLOEXEC
                )
                stdout, stderr = child.communicate(timeout=10)
                self.assertEqual(child.returncode, 0, msg=f"child stderr={stderr!r}")
                self.assertEqual(message, b"H")
                self.assertFalse(flags & getattr(socket, "MSG_CTRUNC", 0))

                child_info = json.loads(stdout.strip())
                received_fds = array.array("i")
                sender_credentials = None
                for level, kind, data in ancdata:
                    if level != socket.SOL_SOCKET:
                        continue
                    if kind == socket.SCM_RIGHTS:
                        usable = len(data) - (len(data) % received_fds.itemsize)
                        received_fds.frombytes(data[:usable])
                    elif kind == socket.SCM_CREDENTIALS:
                        self.assertGreaterEqual(len(data), struct.calcsize("3i"))
                        sender_credentials = struct.unpack("3i", data[: struct.calcsize("3i")])

                self.assertEqual(len(received_fds), 1)
                self.assertIsNotNone(sender_credentials)
                received_fd = received_fds[0]
                try:
                    received_stat = os.fstat(received_fd)
                    source_stat = os.fstat(source_fd)
                    self.assertEqual(
                        (received_stat.st_dev, received_stat.st_ino),
                        (source_stat.st_dev, source_stat.st_ino),
                    )
                    fd_flags = fcntl.fcntl(received_fd, fcntl.F_GETFD)
                    self.assertTrue(fd_flags & fcntl.FD_CLOEXEC)
                finally:
                    os.close(received_fd)

                self.assertEqual(peercred_snapshot[0], os.getpid())
                self.assertNotEqual(peercred_snapshot[0], child.pid)
                self.assertEqual(sender_credentials[0], child.pid)
                self.assertEqual(sender_credentials[1], child_info["uid"])
                self.assertEqual(sender_credentials[2], child_info["gid"])
                self.assertEqual(child_info["pid"], child.pid)
                self.assertEqual(sender_credentials[1], os.getuid())
                self.assertEqual(sender_credentials[2], os.getgid())
            finally:
                receiver.close()
                try:
                    sender.close()
                except OSError:
                    pass
                os.close(source_fd)

    def test_peercred_on_accepted_pathname_socket_identifies_connecting_child(self):
        with tempfile.TemporaryDirectory(prefix="servo-unix-cred-connect-") as root:
            socket_path = os.path.join(root, "service.sock")
            listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            listener.bind(socket_path)
            listener.listen(1)
            listener.settimeout(10)
            child = subprocess.Popen(
                [sys.executable, "-c", CONNECTING_CLIENT, socket_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            connection = None
            try:
                connection, _ = listener.accept()
                self.assertEqual(connection.recv(1), b"C")
                peercred = self._peercred(connection)
                stdout, stderr = child.communicate(timeout=10)
                self.assertEqual(child.returncode, 0, msg=f"child stderr={stderr!r}")
                self.assertEqual(peercred[0], child.pid)
                self.assertEqual(peercred[1], os.getuid())
                self.assertEqual(peercred[2], os.getgid())
            finally:
                if connection is not None:
                    connection.close()
                listener.close()
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
