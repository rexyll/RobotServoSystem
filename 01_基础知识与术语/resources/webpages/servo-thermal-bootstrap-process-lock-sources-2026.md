# POSIX checkpoint file-locking source notes

获取日期：2026-12-10。

## SRC-01-1074 — Python `fcntl` documentation
- Official URL: https://docs.python.org/3/library/fcntl.html
- The `fcntl` module is available on Unix systems; `flock(fd, operation)` accepts a file descriptor and raises `OSError` on failure.
- `LOCK_EX` requests an exclusive lock; `LOCK_NB` makes the request nonblocking. A conflict is reported as `OSError` with an errno such as EACCES or EAGAIN.
- Applicability: Python API contract used by the checkpoint CLI. The documentation does not promise cross-platform availability.

## SRC-01-1075 — Linux man-pages, `flock(2)`
- Official URL: https://man7.org/linux/man-pages/man2/flock.2.html
- Linux man-pages 6.19, dated 2026-02-08; page accessed 2026-12-10.
- `flock` provides shared/exclusive advisory locks. `LOCK_EX | LOCK_NB` fails rather than waiting when an incompatible lock is held.
- The lock is associated with an open file description and is released by `LOCK_UN` or when all associated file descriptors close.
- Advisory semantics mean non-cooperating programs may ignore the lock. NFS/SMB behavior depends on platform, protocol and mount/server configuration; this knowledge base does not claim distributed filesystem validation.

## Engineering use and limitations
The implementation uses a persistent `<checkpoint>.lock` sidecar and holds the exclusive lock from before checkpoint loading until after computation and output. The JSON owner record is diagnostic metadata, not authoritative lock state. The local POSIX behavior is covered by unit/subprocess tests; remote filesystem behavior and power-loss durability are not tested.
