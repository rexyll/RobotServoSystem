# 56.358 openat2 RESOLVE_* audit checklist

- [ ] Test host is Linux x86_64 and syscall 437 mapping is applicable.
- [ ] Kernel supports openat2; ENOSYS is reported as skipped capability, not a successful test.
- [ ] struct open_how is zero initialized and size equals ctypes.sizeof(OpenHow).
- [ ] Positive in-tree relative path works under RESOLVE_BENEATH.
- [ ] BENEATH rejects .. escape, absolute pathname, relative symlink escape and absolute symlink.
- [ ] IN_ROOT rebases absolute pathname and absolute symlink target at dirfd.
- [ ] IN_ROOT clamps .. at the supplied root.
- [ ] NO_SYMLINKS rejects intermediate and final symlink components.
- [ ] O_NOFOLLOW control demonstrates final-component-only semantics.
- [ ] NO_MAGICLINKS rejects procfs /proc/self/fd magic-link traversal.
- [ ] NO_XDEV test establishes a distinct /proc mount fixture before asserting EXDEV.
- [ ] EAGAIN race semantics are documented but not claimed tested deterministically.
- [ ] No production path or lock strategy is modified.
