# Reference notes — openat2 containment and path-race handling (56.359)

## SRC-01 — Linux man-pages openat2(2)
URL: https://dyn.manpages.debian.org/trixie/manpages-dev/openat2.2
Accessed: 2026-12-14
Key points:
- RESOLVE_BENEATH rejects resolution outside dirfd and documents EAGAIN when the kernel cannot prove that .. did not escape under a race.
- RESOLVE_IN_ROOT has a similar EAGAIN condition for .. escape races.
- EXDEV indicates a detected root escape under BENEATH/IN_ROOT.
- Caller may choose to retry EAGAIN; an application should make its retry bound and failure behavior explicit.

## SRC-02 — Linux UAPI openat2.h
URL: https://code.googlesource.com/linux/torvalds/linux/%2B/3a2976df778a9af95e91f7ff88008b4517ddc658/include/uapi/linux/openat2.h
Accessed: 2026-12-14
Key points:
- RESOLVE_BENEATH blocks lexical escapes such as .., symlinks and absolute paths which escape dirfd.
- RESOLVE_NO_MAGICLINKS can be combined with BENEATH to make the intended policy explicit.
