# O_TMPFILE directory-fsync error recovery checklist — 56.373

## Failure evidence
- [ ] Record that renameat2 returned success before attempting directory fsync.
- [ ] Record directory fsync errno and timestamp; distinguish EIO, ENOSPC, EROFS, EDQUOT and unsupported-operation errors.
- [ ] Keep “final currently visible” separate from “directory entry sync confirmed”.
- [ ] Do not roll back, delete final, or repeat rename solely because directory fsync returned an error.

## Recovery validation
- [ ] Acquire the exclusive publisher/recovery lock.
- [ ] Open final through fixed dirfd with O_NOFOLLOW.
- [ ] Check regular-file type, dev/inode, size, SHA-256, schema, transaction UUID and generation lineage.
- [ ] If any evidence mismatches or ownership is ambiguous, fail closed and preserve evidence.
- [ ] If final matches the trusted transaction, classify as RENAMED_SYNC_PENDING / DIRECTORY_SYNC_ERROR.

## Retry and completion
- [ ] Resolve the underlying cause where applicable (storage pressure, quota, read-only state, hardware or filesystem errors).
- [ ] Retry fsync(directory_fd) without silently downgrading to file-only fsync.
- [ ] Only after fsync returns success, mark DIRECTORY_SYNCED for the requested protocol stage.
- [ ] If retry fails, retain errno and transaction evidence; avoid tight unbounded retry loops.
- [ ] Do not interpret a synthetic errno test as a real disk-full, device-I/O, kernel-crash or power-loss test.
