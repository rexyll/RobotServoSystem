# Reference notes — Linux filesystem UID vs effective UID (56.364)

## SRC-01 — Linux credentials(7)
URL: https://man7.org/linux/man-pages/man7/credentials.7.html
Accessed: 2026-12-14
- Linux filesystem UID/GID are used with supplementary groups for filesystem access checks.
- EUID changes automatically update FSUID; setfsuid can make filesystem UID differ from EUID.
- RUID/EUID/saved UID and FSUID are distinct credentials.

## SRC-02 — Linux setfsuid(2)
URL: https://man7.org/linux/man-pages/man2/setfsuid.2.html
Accessed: 2026-12-14
- setfsuid changes the identity used for filesystem permission checks.
- It normally matches EUID; setfsuid can diverge it.
- Unprivileged callers may set FSUID to their real, effective, saved-set or current FSUID.
- Return value is the previous FSUID on both success and failure; to verify a change, inspect a subsequent setfsuid(-1) query or kernel credential reporting.

## SRC-03 — Linux proc_sys_fs(5)
URL: https://www.man7.org/linux/man-pages/man5/proc_sys_fs.5.html
Accessed: 2026-12-14
- protected_symlinks owner exception compares the follower's filesystem UID with the symlink owner UID.
