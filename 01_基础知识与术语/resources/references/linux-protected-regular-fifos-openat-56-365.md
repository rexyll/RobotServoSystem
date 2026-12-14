# Reference notes — Linux protected_regular / protected_fifos (56.365)

## SRC-01 — Linux kernel sysctl documentation
URL: https://docs.kernel.org/6.13/admin-guide/sysctl/fs.html
Accessed: 2026-12-14
- protected_regular=0: no restriction.
- value 1: block O_CREAT open of existing regular file not owned by caller or containing directory owner in world-writable sticky directory.
- value 2: also apply to group-writable sticky directories.
- protected_fifos has the same 0/1/2 directory scope, for existing FIFOs.

## SRC-02 — Linux open(2)
URL: https://man7.org/linux/man-pages/man2/open.2.html
Accessed: 2026-12-14
- O_CREAT with enabled protected_regular/protected_fifos can return EACCES where the existing object is a regular file/FIFO, its owner is neither caller nor directory owner, and directory is world- or group-writable and sticky.
- O_CREAT|O_EXCL on an existing pathname returns EEXIST.

## SRC-03 — Linux man-pages proc_sys_fs(5)
URL: https://www.man7.org/linux/man-pages/man5/proc_sys_fs.5.html
Accessed: 2026-12-14
- Sysctl values 0/1/2 and the sticky-directory owner exceptions are documented for both controls.

## Test note
The test reads actual host sysctl values (0, 1, or 2), does not change them, and checks mode-specific expectations for both world-writable and group-writable sticky directories.
