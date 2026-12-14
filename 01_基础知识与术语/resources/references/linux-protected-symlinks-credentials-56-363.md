# Reference notes — Linux protected_symlinks (56.363)

## SRC-01 — Linux man-pages proc_sys_fs(5)
URL: https://www.man7.org/linux/man-pages/man5/proc_sys_fs.5.html
Accessed: 2026-12-14
Relevant section: /proc/sys/fs/protected_symlinks
- value 0: no restrictions on following symlinks.
- value 1: for a symlink in a sticky world-writable directory, following is permitted when follower filesystem UID matches symlink owner UID, or the symlink and parent directory have the same owner UID, or the link is not in such a directory.
- Other follows in the protected directory fail with EACCES.
- The restriction exists since Linux 3.6 and is intended to reduce sticky-directory symlink TOCTOU attacks.

## SRC-02 — Linux man-pages credentials(7)
URL: https://man7.org/linux/man-pages/man7/credentials.7.html
Accessed: 2026-12-14
- Filesystem UID is normally the effective UID, but it is a distinct credential and can be changed separately with setfsuid(2).

## Execution note
The CI test reads the host sysctl and requires value 1. It never changes the sysctl and uses existing nobody / daemon accounts only.
