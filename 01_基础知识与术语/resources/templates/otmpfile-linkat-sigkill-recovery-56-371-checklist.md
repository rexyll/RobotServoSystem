# O_TMPFILE/linkat SIGKILL staging recovery checklist — 56.371

## Fault injection
- [ ] Confirm payload write and `fsync(file_fd)` completed.
- [ ] Confirm `linkat` succeeded and staging name is visible.
- [ ] Record transaction UUID, expected generation, dev/inode, size and SHA-256.
- [ ] Send SIGKILL before `renameat2`; wait/reap the child.

## Post-kill inspection
- [ ] Confirm final still references the old generation.
- [ ] Open stage relative to a fixed directory fd with `O_NOFOLLOW`.
- [ ] Use `fstat` to confirm regular-file type.
- [ ] Compare dev/inode with the publisher's recorded identity.
- [ ] Reject unexpected link count, size, SHA-256, schema or generation lineage.
- [ ] Do not use PID existence or mtime alone to classify a stage as stale.

## Recovery authorization
- [ ] Acquire the same exclusive publisher/recovery lock used by normal publication.
- [ ] Confirm the old publisher cannot still mutate staging; do not rely only on PID because PIDs can be reused.
- [ ] Determine whether this exact transaction may replace the current final generation.
- [ ] If valid and authorized, use `renameat2(flags=0)`; use `RENAME_NOREPLACE` only when final must be absent.
- [ ] If any check fails or multiple generations are ambiguous, do not auto-promote.

## Cleanup and durability
- [ ] Unlink only the exact staging entry after owner termination, lock acquisition and identity validation.
- [ ] Restrict directory write access; account for pathname TOCTOU between check and unlink.
- [ ] Preserve suspect staging as evidence or quarantine.
- [ ] If crash/power-loss durability is required, separately fsync the directory after linkat and after final rename.
- [ ] Do not claim SIGKILL tests prove kernel-crash or power-loss durability.
