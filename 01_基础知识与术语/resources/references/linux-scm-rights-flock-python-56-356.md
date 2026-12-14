# Reference notes — Linux SCM_RIGHTS / flock / Python socket (56.356)

## SRC-01 — Linux unix(7)
URL: https://www.man7.org/linux/man-pages/man7/unix.7.html
Accessed: 2026-12-14
Key points:
- SCM_RIGHTS sends or receives open file descriptors over AF_UNIX ancillary messages.
- More precisely, a reference to an open file description is passed; the receiver generally gets a different descriptor number.
- Semantics are equivalent to duplicating the descriptor into the receiver's descriptor table.
- An undersized ancillary buffer may truncate control data; excess descriptors are closed.

## SRC-02 — Linux flock(2)
URL: https://man7.org/linux/man-pages/man2/flock.2.html
Accessed: 2026-12-14
Key points:
- flock locks are associated with open file descriptions.
- Duplicate descriptors from dup/fork refer to the same lock; LOCK_UN using any duplicate releases it.
- Independent open calls on the same file are treated independently and can conflict.

## SRC-03 — Linux recvmsg(2)
URL: https://www.man7.org/linux/man-pages/man2/recvmsg.2.html
Accessed: 2026-12-14
Key points:
- MSG_CMSG_CLOEXEC (Linux 2.6.23+) sets close-on-exec for descriptors received with SCM_RIGHTS.

## SRC-04 — Python socket documentation
URL: https://docs.python.org/3/library/socket.html
Accessed: 2026-12-14
Key points:
- On Unix platforms, sendmsg/recvmsg can pass file descriptors over AF_UNIX sockets using SOL_SOCKET/SCM_RIGHTS.
- Python 3.9 added send_fds/recv_fds helpers on Unix platforms supporting the underlying mechanism.
- recvmsg accepts flags; using Linux MSG_CMSG_CLOEXEC in the receive call makes the close-on-exec requirement explicit.
