# O_TMPFILE cross-directory rename fsync checklist — 56.375

## Pre-conditions
- [ ] Open and retain separate dirfds for staging parent and final parent.
- [ ] Confirm rename source and target are on the same mounted filesystem; st_dev equality alone is not enough for all bind-mount cases.
- [ ] Write complete payload to O_TMPFILE and fsync the file fd.
- [ ] linkat the staging name relative to staging dirfd.

## Durable-stage barrier
- [ ] If staging must be a recoverable pre-rename candidate, fsync staging dirfd after linkat.
- [ ] If this fsync fails, retain old final and do not execute renameat2.
- [ ] Retry after resolving the cause; validate staging transaction identity and digest.

## Cross-directory rename and post-rename barriers
- [ ] Execute renameat2 with staging dirfd as olddirfd and final dirfd as newdirfd.
- [ ] After rename, remember that both parent directories changed.
- [ ] Under destination-first recovery policy, fsync final dirfd first.
- [ ] If final dir fsync fails, do not yet fsync source staging directory's removal; retain the previously synced stage as a possible recovery copy.
- [ ] After final dir fsync succeeds, fsync staging dirfd to request persistence of stage-name removal.
- [ ] If source dir fsync fails, handle a possible duplicate stale stage by transaction UUID/inode/hash; do not republish it blindly.

## Evidence limits
- [ ] Distinguish runtime atomic rename from cross-directory crash durability.
- [ ] Document that destination-first/source-second is an application recovery policy, not a universal filesystem guarantee.
- [ ] Do not use same st_dev alone to assume same mount; handle EXDEV.
- [ ] Do not claim process tests simulate kernel crash or power loss.
