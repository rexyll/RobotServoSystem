# O_TMPFILE rename-complete / directory-fsync-pending checklist — 56.372

## Fault injection
- [ ] Confirm file payload write and `fsync(file_fd)` succeeded.
- [ ] Confirm linkat created staging and renameat2 returned success.
- [ ] Confirm staging name is absent and final references the new inode.
- [ ] Record transaction UUID, generation, dev/inode, size and SHA-256.
- [ ] Send SIGKILL before any `fsync(directory_fd)` in the publisher.

## Recovery classification
- [ ] Acquire the exclusive publisher/recovery lock.
- [ ] Open final relative to fixed dirfd with `O_NOFOLLOW`.
- [ ] Verify regular-file type, dev/inode, size, full SHA-256 and checkpoint/schema generation.
- [ ] If final exactly matches this transaction, classify rename as already completed; do not retry rename on a missing stage.
- [ ] If final does not match, fail closed; do not infer success from stage absence alone.
- [ ] Do not automatically roll back or overwrite an unrelated final generation.

## Durability completion
- [ ] When final is verified, fsync the directory fd to complete the pending directory-sync request.
- [ ] Record fsync failures as “new final visible, directory durability unconfirmed”.
- [ ] Do not claim that process-kill tests prove power-loss behavior.
- [ ] If pre-rename staging must survive a system crash, separately fsync the directory after linkat, then rename and fsync the directory again.
