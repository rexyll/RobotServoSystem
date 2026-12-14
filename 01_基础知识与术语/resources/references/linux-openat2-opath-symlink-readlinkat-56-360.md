# Reference notes — O_PATH symlink handles and empty-path readlinkat (56.360)

## SRC-01 — Linux openat2(2)
URL: https://man7.org/linux/man-pages/man2/openat2.2.html
Accessed: 2026-12-14
Key points:
- RESOLVE_NO_SYMLINKS rejects symlink resolution in all components and implies RESOLVE_NO_MAGICLINKS.
- If trailing basename is a symlink and how.flags includes both O_PATH and O_NOFOLLOW, openat2 returns an O_PATH fd referring to the symlink itself.
- With RESOLVE_NO_MAGICLINKS, the same O_PATH|O_NOFOLLOW special case returns a handle to a final magic link rather than traversing it.

## SRC-02 — Linux open(2)/openat(2)
URL: https://man7.org/linux/man-pages/man2/openat.2.html
Accessed: 2026-12-14
Key points:
- O_PATH obtains a reference to a filesystem object without requiring read permission on the object itself.
- For a final symlink with O_NOFOLLOW, the returned descriptor refers to the symlink inode.
- That descriptor may be used with fstatat/readlinkat empty pathname and other fd-relative APIs.

## SRC-03 — Linux readlinkat(2)
URL: https://www.man7.org/linux/man-pages/man2/readlinkat.2.html
Accessed: 2026-12-14
Key points:
- Since Linux 2.6.39, empty pathname makes readlinkat operate on the symlink referred to by dirfd, obtained using O_PATH|O_NOFOLLOW.
- readlinkat does not append NUL; return value equal to buffer size may indicate truncation.

## Test note
The special case only concerns the final component. Intermediate symlinks remain blocked by RESOLVE_NO_SYMLINKS.
