# Reference notes — Linux protected_hardlinks (56.362)

## SRC-01 — Linux man-pages proc_sys_fs(5)
URL: https://www.man7.org/linux/man-pages/man5/proc_sys_fs.5.html
Accessed: 2026-12-14
Relevant section: /proc/sys/fs/protected_hardlinks
- value 0: no additional hard-link creation restriction.
- value 1: link creation allowed when CAP_FOWNER is effective in the governing user namespace and target UID is mapped; or filesystem UID matches target owner; or target is a regular file, not setuid, not simultaneously setgid+group-executable, and caller has both read and write access.
- This restriction has existed since Linux 3.6; it mitigates hard-link based TOCTOU and cross-privilege boundary attacks.

## SRC-02 — Linux man-pages link(2)
URL: https://man7.org/linux/man-pages/man2/link.2.html
Accessed: 2026-12-14
- link/linkat creates another name for the same inode; hard-link creation denied by protected_hardlinks reports EPERM.
- linkat permits destination resolution relative to newdirfd, which is used by the test child receiving an already-open destination directory fd.

## Execution note
The test only reads the host sysctl. The CI harness runs as root via sudo, but performs unprivileged creation attempts after dropping to the existing nobody account. No sysctl value is changed.
