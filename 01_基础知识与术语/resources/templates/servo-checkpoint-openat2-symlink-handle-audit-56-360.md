# 56.360 O_PATH symlink-handle audit checklist

- [ ] Linux x86_64 and openat2 syscall support confirmed.
- [ ] open_how is zero initialized with valid O_PATH / O_NOFOLLOW / O_CLOEXEC flags.
- [ ] Final symlink + RESOLVE_NO_SYMLINKS returns O_PATH fd to S_IFLNK.
- [ ] readlinkat(fd, "") reads target text from the pinned symlink inode.
- [ ] Atomic path replacement changes path inode but not the pinned fd inode / readlink target.
- [ ] Intermediate symlink component still returns ELOOP.
- [ ] Ordinary open of final symlink with RESOLVE_NO_SYMLINKS returns ELOOP.
- [ ] NO_MAGICLINKS blocks ordinary traversal of procfs fd magic link.
- [ ] O_PATH|O_NOFOLLOW special case returns final magic-link handle.
- [ ] readlinkat return length and potential truncation are handled.
- [ ] No production symlink policy is changed.
