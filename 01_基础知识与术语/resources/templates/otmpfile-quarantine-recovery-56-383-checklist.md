# Quarantine intermediate-state recovery checklist — 56.383

## Identity and final validation
- [ ] Acquire the exclusive checkpoint recovery lock.
- [ ] Verify final through final dirfd + O_NOFOLLOW: regular file, transaction UUID, generation, dev/inode, size and SHA-256.
- [ ] Open the quarantine entry with O_PATH | O_NOFOLLOW; use fstat to reject symlink, directory and special files.
- [ ] Verify quarantine dev/inode, payload length and SHA-256 against the trusted transaction.

## Reconcile both names
- [ ] If quarantine is missing and stage is missing, classify as ALREADY_CLEANED only after final validation.
- [ ] If quarantine is missing but stage exists, do not claim cleanup complete; move/reconcile stage separately.
- [ ] If stage reappears with same dev/inode as quarantine, treat as duplicate hard-link alias and require explicit reconciliation.
- [ ] If stage is a different inode or type, preserve it as a collision.

## Resume cleanup
- [ ] fsync quarantine dirfd and staging dirfd before unlink.
- [ ] On any sync error, keep quarantine entry for retry.
- [ ] Re-verify final after directory sync.
- [ ] unlink only the verified quarantine name.
- [ ] fsync quarantine dirfd after unlink.
- [ ] Keep mismatched entries as evidence; never auto-delete them.
