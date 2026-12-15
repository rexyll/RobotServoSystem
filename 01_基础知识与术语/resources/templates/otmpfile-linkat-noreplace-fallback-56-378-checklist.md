# linkat(stage, final) no-overwrite publication checklist — 56.378

## Capability gate
- [ ] Confirm source and target are on the same mounted filesystem.
- [ ] Confirm the candidate is a regular checkpoint file for which hard links are permitted.
- [ ] Confirm link count/permissions/filesystem policies allow another hard link.
- [ ] Do not treat EOPNOTSUPP, EPERM, EMLINK or EXDEV as permission to use an overwrite operation.
- [ ] On NFS/RPC ambiguity, inspect both names and transaction identity rather than trusting errno alone.

## Publish
- [ ] Write complete payload to O_TMPFILE and fsync the file fd.
- [ ] linkat the unique staging name.
- [ ] If durable-stage is promised, fsync the staging parent directory.
- [ ] Call linkat(stage, final) directly; do not use stat-then-link as a substitute.
- [ ] On EEXIST, preserve both the existing final and the losing stage candidate.
- [ ] On success, verify stage and final are the same dev/inode and match size/SHA-256/transaction.

## Complete and recover
- [ ] fsync the final parent directory before stage cleanup.
- [ ] Unlink only the winner's stage name after final verification and successful final-directory sync.
- [ ] fsync the staging parent directory after unlink.
- [ ] If final-dir fsync fails, keep stage; do not roll back final.
- [ ] If source-dir fsync fails, reconcile a possible same-inode stale stage using the 56.376 rules.
- [ ] Never re-run linkat over an existing final or fall back to ordinary overwrite rename.
