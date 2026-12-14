# 56.366 O_TMPFILE publication audit checklist

- [ ] Confirm Linux and filesystem O_TMPFILE support; unsupported filesystems are skipped, not passed.
- [ ] O_TMPFILE is combined with O_RDWR/O_WRONLY and valid mode.
- [ ] Unnamed inode reports st_nlink=0 and does not appear in directory enumeration.
- [ ] Last fd close without publication removes the anonymous inode.
- [ ] AT_EMPTY_PATH test runs only with effective CAP_DAC_READ_SEARCH.
- [ ] Procfs fallback uses /proc/self/fd/N and AT_SYMLINK_FOLLOW.
- [ ] Published file has the same dev/inode as original tmpfile fd and st_nlink=1.
- [ ] O_TMPFILE|O_EXCL cannot be published; procfs path reports ENOENT.
- [ ] linkat to existing basename returns EEXIST and preserves old contents.
- [ ] New basename publication succeeds without replacing existing objects.
- [ ] No production file format, fsync policy, recovery protocol or lock strategy is inferred.
