# O_TMPFILE directory-fsync ordering checklist — 56.374

## Choose the publication promise
- [ ] Decide whether recovery must rely on the staging pathname after a system crash before rename.
- [ ] If not, record final-only policy; do not advertise staging as a durable recovery point.
- [ ] If yes, require a directory fsync after linkat and before renameat2.

## Durable-stage policy
- [ ] Write the complete payload and fsync the O_TMPFILE fd.
- [ ] linkat creates the staging name.
- [ ] fsync the containing directory fd; if it fails, remain in STAGING_SYNC_ERROR and do not rename.
- [ ] On retry, revalidate staging inode, payload digest and generation before fsyncing the directory again.
- [ ] Only after stage directory fsync succeeds, execute renameat2.
- [ ] fsync the directory again after renameat2 to request final-name persistence.

## Final-only policy
- [ ] Write and fsync O_TMPFILE payload.
- [ ] linkat and renameat2; omit the pre-rename directory fsync only when staging durability is not promised.
- [ ] fsync the directory after renameat2.
- [ ] Document that a stage left by a process crash before rename is not guaranteed durable after system crash.

## Evidence boundaries
- [ ] Distinguish file fsync from directory-entry fsync.
- [ ] Record errno and phase for each directory fsync.
- [ ] Do not infer power-loss behavior from local syscall-order tests.
