# Reference notes — Linux openat2 RESOLVE_* (56.358)

## SRC-01 — Linux man-pages, openat2(2), Debian trixie
URL: https://dyn.manpages.debian.org/trixie/manpages-dev/openat2.2
Accessed: 2026-12-14
- openat2 extends openat; relative path resolves from dirfd; absolute paths ignore dirfd except RESOLVE_IN_ROOT.
- open_how is extensible and must be zero-filled; size is sizeof(struct open_how).
- RESOLVE_BENEATH rejects paths that escape dirfd and absolute paths / absolute symlinks.
- RESOLVE_IN_ROOT treats dirfd as a temporary per-lookup root; absolute paths and absolute symlink targets are resolved inside it; .. is clamped.
- RESOLVE_NO_SYMLINKS blocks symlinks in all components and implies NO_MAGICLINKS; O_NOFOLLOW affects final component only.
- RESOLVE_NO_MAGICLINKS blocks procfs-style magic links.
- RESOLVE_NO_XDEV blocks mount point crossings including bind mounts.
- EXDEV: root escape under BENEATH/IN_ROOT or mount crossing under NO_XDEV; ELOOP: blocked symlinks / magic links; EAGAIN: kernel could not prove that .. did not escape during a race.
- openat2 available since Linux 5.6; glibc has no wrapper, use syscall(2).

## SRC-02 — Linux UAPI header openat2.h
URL: https://code.googlesource.com/linux/torvalds/linux/%2B/3a2976df778a9af95e91f7ff88008b4517ddc658/include/uapi/linux/openat2.h
Accessed: 2026-12-14
- struct open_how contains three __u64 fields: flags, mode, resolve.
- RESOLVE_NO_XDEV=0x01; NO_MAGICLINKS=0x02; NO_SYMLINKS=0x04; BENEATH=0x08; IN_ROOT=0x10; CACHED=0x20.

## SRC-03 — Linux asm-generic syscall numbers
URL: https://github.com/torvalds/linux/blob/master/include/uapi/asm-generic/unistd.h
Accessed: 2026-12-14
- __NR_openat2 is 437 in the asm-generic syscall table. The test harness is deliberately limited to x86_64 and checks architecture before using its syscall mapping.

## Test scope caveat
No mount namespace, bind mount creation, permission escalation or production checkpoint path code is changed. The NO_XDEV fixture uses procfs only when it is a distinct device from the temporary test directory.
