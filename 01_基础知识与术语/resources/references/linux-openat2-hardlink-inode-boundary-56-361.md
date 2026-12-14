# Reference notes — hard links, inode identity and path confinement (56.361)

## SRC-01 — Linux link(2)
URL: https://man7.org/linux/man-pages/man2/link.2.html
Accessed: 2026-12-14
Key points:
- link() creates a new hard link name for an existing file.
- The new name is not overwritten if it already exists.
- Hard links cannot span filesystems.

## SRC-02 — Linux symlink(7)
URL: https://man7.org/linux/man-pages/man7/symlink.7.html
Accessed: 2026-12-14
Key points:
- A hard link is a reference to the same underlying inode; the object is indistinguishable through either name.
- Hard links may not refer to directories and cannot refer to files on different filesystems.

## SRC-03 — Linux openat2(2)
URL: https://man7.org/linux/man-pages/man2/openat2.2.html
Accessed: 2026-12-14
Key points:
- RESOLVE_BENEATH restricts pathname resolution to descendants of dirfd and rejects escape through symlinks/absolute paths/.. .
- RESOLVE_NO_XDEV rejects mount-point traversal, including bind mounts.
- These are pathname resolution policies; they do not assert unique inode naming or trusted file provenance.

## Scope note
The test checks same-device local hard links and flock conflict on the CI runner filesystem; it does not generalize filesystem-specific flock behavior to NFS/SMB/FUSE.
