# Reference notes — Linux O_TMPFILE / linkat (56.366)

## SRC-01 — Linux open(2)
URL: https://man7.org/linux/man-pages/man2/open.2.html
Accessed: 2026-12-14
Relevant section: O_TMPFILE
- O_TMPFILE (Linux 3.11+) creates an unnamed regular inode in the filesystem containing the specified directory.
- The file is removed when the last fd closes unless given a name.
- Must be combined with O_RDWR or O_WRONLY; open mode controls its permissions.
- Without O_EXCL, linkat(fd, "", ..., AT_EMPTY_PATH) can publish it.
- AT_EMPTY_PATH requires CAP_DAC_READ_SEARCH; /proc/self/fd/N with AT_SYMLINK_FOLLOW is the documented alternative when procfs is mounted.
- O_TMPFILE|O_EXCL prevents linking the anonymous inode into the filesystem.
- Only a subset of filesystems support O_TMPFILE; EOPNOTSUPP indicates missing filesystem support.

## SRC-02 — Linux linkat(2)
URL: https://man7.org/linux/man-pages/man2/linkat.2.html
Accessed: 2026-12-14
- AT_EMPTY_PATH links the file referenced by olddirfd; normally requires CAP_DAC_READ_SEARCH.
- Procfs fallback uses linkat(AT_FDCWD, "/proc/self/fd/N", newdirfd, newname, AT_SYMLINK_FOLLOW).
- EEXIST indicates the newpath already exists; no replacement is performed.
- Procfs path for O_TMPFILE|O_EXCL returns ENOENT.

## SRC-03 — Linux proc_sys_fs(5) and filesystem caveat
URL: https://www.man7.org/linux/man-pages/man5/proc_sys_fs.5.html
Accessed: 2026-12-14
- Not used to change sysctls in this task; filesystem policy remains unchanged.
