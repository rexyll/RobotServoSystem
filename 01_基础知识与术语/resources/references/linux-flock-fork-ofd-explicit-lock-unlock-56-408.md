# Linux flock(2) — fork inherited OFD and explicit LOCK_UN

- Source ID: SRC-01-1197 (existing source registration in ../sources.md).
- Official manual: https://man7.org/linux/man-pages/man2/flock.2.html
- Relevant documented semantics: flock locks are associated with an open-file description; descriptors created by dup(2) or inherited across fork(2) refer to the same lock. An explicit LOCK_UN through one such descriptor removes the lock associated with that OFD, even when another process still has another descriptor referencing it.
- Distinction used in research:
  - close(fd) drops one descriptor reference; the lock normally remains while another reference to the same OFD remains open.
  - flock(fd, LOCK_UN) changes the shared OFD lock state immediately; it is not equivalent to merely closing one duplicate.
- This note is an explanatory extract for research 56.408, not a replacement for the official manual. Kernel/filesystem-specific network-lock behavior remains outside this local Linux test.
- Access date: 2026-12-16.
