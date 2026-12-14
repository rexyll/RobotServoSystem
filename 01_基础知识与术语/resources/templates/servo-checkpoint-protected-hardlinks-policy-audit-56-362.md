# 56.362 protected_hardlinks audit checklist

- [ ] Harness runs as root and confirms effective CAP_FOWNER separately.
- [ ] Read /proc/sys/fs/protected_hardlinks; never modify it.
- [ ] If sysctl != 1, report skip rather than pass.
- [ ] Existing nobody account is used; no account or system file is created.
- [ ] Unprivileged child clears supplementary groups, then drops gid/uid.
- [ ] Child creates hard link relative to inherited destination directory fd.
- [ ] Non-owner readable-only target returns EPERM.
- [ ] Non-owner read/write regular target without special bits succeeds.
- [ ] Filesystem UID / file owner match permits link.
- [ ] Setuid target is denied to non-owner despite read/write mode.
- [ ] Setgid+group-execute target is denied to non-owner despite read/write mode.
- [ ] Effective CAP_FOWNER permits its explicit privileged exception.
- [ ] Verify source and alias dev/inode and nlink after successful links.
- [ ] No sysctl, account database, production policy or checkpoint file is changed.
