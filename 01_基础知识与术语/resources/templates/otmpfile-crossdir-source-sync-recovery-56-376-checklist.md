# Cross-directory source-directory fsync recovery checklist — 56.376

## Transaction state
- [ ] Verify destination/final directory fsync succeeded.
- [ ] Record source/staging directory fsync error and errno.
- [ ] Acquire publisher/recovery exclusive lock.
- [ ] Verify final using final dirfd + O_NOFOLLOW: transaction UUID, generation, dev/inode, size, SHA-256 and schema.

## Staging reconciliation
- [ ] If stage is absent, retry source directory fsync as required.
- [ ] If stage exists, open via staging dirfd + O_NOFOLLOW and fstat.
- [ ] Require regular-file type and exact same dev/inode as verified final.
- [ ] Verify payload size and SHA-256 against trusted transaction metadata.
- [ ] If all checks pass, classify only as duplicate alias; unlink stage, then fsync staging dirfd.
- [ ] Never rename the stale alias over final again.
- [ ] If inode/type/hash differs, preserve for manual or policy-driven arbitration.

## Fail closed
- [ ] If final fails identity/hash/schema/generation validation, preserve both names and evidence.
- [ ] Do not infer success from stage absence alone.
- [ ] Treat synthetic alias tests as recovery logic validation, not journal replay or power-loss evidence.
