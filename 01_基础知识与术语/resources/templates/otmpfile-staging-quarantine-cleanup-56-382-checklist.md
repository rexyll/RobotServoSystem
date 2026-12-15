# Staging cleanup via private quarantine checklist — 56.382

## Preconditions
- [ ] Acquire the same exclusive checkpoint lock used by publisher and recovery.
- [ ] Verify final using final dirfd + O_NOFOLLOW: regular file, transaction UUID, generation, dev/inode, size and SHA-256.
- [ ] Use a private quarantine directory owned by the service identity and mode 0700.
- [ ] Keep staging, quarantine and final dirfds open; require the same mounted filesystem and handle EXDEV explicitly.
- [ ] Generate a unique quarantine name; never reuse an arbitrary path.

## Move before delete
- [ ] Atomically move the current staging name with renameat2(RENAME_NOREPLACE).
- [ ] On EEXIST, leave both paths unchanged.
- [ ] On success, fsync quarantine dirfd and staging dirfd before destructive cleanup.
- [ ] If either directory sync fails, keep the quarantined item and enter QUARANTINE_MOVE_SYNC_ERROR.

## Verify and remove
- [ ] Open the quarantined name with O_PATH | O_NOFOLLOW.
- [ ] Require S_ISREG; reject symlink, directory, device and other special entries.
- [ ] Compare dev/inode to trusted transaction metadata.
- [ ] Re-open with O_RDONLY | O_NOFOLLOW and verify exact length, SHA-256 and generation.
- [ ] Re-verify final still references the same transaction.
- [ ] Only then unlink the quarantine name and fsync quarantine dirfd.
- [ ] Keep any mismatched object in quarantine for audit; do not auto-delete or overwrite it.

## Security boundary
- [ ] Restrict write access to staging and quarantine directories; mode 0700 alone does not isolate against other processes with the same UID.
- [ ] Treat this pattern as protection against pathname replacement/accidental races, not a defense against a compromised same-UID process.
- [ ] Do not claim the test demonstrates kernel-crash, journal-replay or power-loss behavior.
