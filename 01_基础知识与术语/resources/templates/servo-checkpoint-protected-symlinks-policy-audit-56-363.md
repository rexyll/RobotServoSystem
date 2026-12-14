# 56.363 protected_symlinks audit checklist

- [ ] Harness runs as root and verifies fs.protected_symlinks=1 without changing it.
- [ ] Only existing nobody and daemon accounts are used.
- [ ] Temporary root is searchable by dropped-privilege children.
- [ ] Sticky + world-writable directory is root-owned and mode 01777.
- [ ] Symlink inode owner is verified using lstat after lchown.
- [ ] Follower child clears supplementary groups and drops gid/uid.
- [ ] Child follows relative symlink via inherited directory fd.
- [ ] Link-owner == follower filesystem UID case is allowed.
- [ ] Link-owner == parent-directory owner case is allowed.
- [ ] Unrelated follower in protected sticky directory receives EACCES.
- [ ] Nonsticky world-writable control permits following.
- [ ] Sticky but not world-writable control permits following.
- [ ] No sysctl, account database, /tmp or production configuration is changed.
