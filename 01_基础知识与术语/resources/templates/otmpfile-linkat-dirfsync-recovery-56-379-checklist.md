# linkat final-directory fsync recovery checklist — 56.379

## Publication evidence
- [ ] Complete O_TMPFILE payload and fsync the file fd.
- [ ] linkat a unique staging name.
- [ ] fsync staging parent directory if durable-stage recovery is promised.
- [ ] linkat(stage, final); record transaction UUID, generation, dev/inode, size and SHA-256.
- [ ] On final-directory fsync error, preserve stage; do not treat final visibility as durable completion.

## Recovery
- [ ] Acquire publisher/recovery lock.
- [ ] Verify stage with fixed staging dirfd + O_NOFOLLOW, fstat, expected dev/inode, size and SHA-256.
- [ ] If final exists, require same inode and complete transaction digest before retrying final dir fsync.
- [ ] If final is absent, retry linkat only after verifying stage and confirming the target is absent.
- [ ] If final is a different inode, preserve both candidates and fail closed.
- [ ] If linkat returns EEXIST during retry, re-open and inspect final identity; do not overwrite.
- [ ] After final directory fsync succeeds, unlink stage and fsync staging parent directory.
- [ ] If stage cleanup sync fails, use the same-inode alias recovery policy; do not repeat final publication.
