# Reference notes — Linux AF_UNIX peer credentials (56.357)

## SRC-01 — Linux unix(7)
URL: https://man7.org/linux/man-pages/man7/unix.7.html
Accessed: 2026-12-14
Relevant sections: pathname socket permissions, abstract sockets, SO_PASSCRED, SO_PEERCRED, SCM_RIGHTS, SCM_CREDENTIALS.
Key points:
- SO_PEERCRED returns credentials in effect at connect/listen/socketpair time.
- SO_PASSCRED causes SCM_CREDENTIALS ancillary data on subsequent received messages.
- Default SCM_CREDENTIALS contains sender PID, real UID and real GID.
- Explicit credentials are kernel-validated; privilege capabilities govern which fields may differ from the sender.
- SCM_RIGHTS and SCM_CREDENTIALS are ancillary controls; check MSG_CTRUNC and size receive buffers.

## SRC-02 — Linux SO_PEERCRED and SCM_CREDENTIALS example
URL: https://man7.org/code/sockets/scm_cred_recv.c.html
Accessed: 2026-12-14
Key point: obtains a ucred structure through SO_PEERCRED on an AF_UNIX peer socket.

## SRC-03 — Linux pathname / abstract socket access
URL: https://man7.org/linux/man-pages/man7/unix.7.html
Accessed: 2026-12-14
Key points:
- Linux pathname socket connection requires write permission to socket object; directory permissions apply.
- Portable code should not rely on socket inode permission semantics as the only security boundary.
- Abstract namespace sockets have no file permission control.
