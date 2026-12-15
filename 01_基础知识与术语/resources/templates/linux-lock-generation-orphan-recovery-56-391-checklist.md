# Immutable lock-generation orphan recovery checklist — 56.391

## Authoritative-state gate
- [ ] Acquire the same namespace guard LOCK_EX used by rotator and generation GC.
- [ ] Re-read the authoritative registry and verify its digest/schema/guard inode.
- [ ] Locate exactly one prepared registry candidate for the next revision.
- [ ] Require candidate revision = authoritative revision + 1.
- [ ] Require candidate generation inventory to equal the authoritative inventory with only the prior active state changed to retained, plus exactly one new active entry.
- [ ] Verify the new generation directory and sidecar dev/inode, type, owner, mode and contents.
- [ ] Require the sidecar LOCK_EX|LOCK_NB probe to succeed.
- [ ] If any check fails, there are multiple candidates, or no matching prepared snapshot exists, preserve all orphan material.

## Quarantine
- [ ] Open quarantine relative to the fixed root dirfd with O_DIRECTORY|O_NOFOLLOW.
- [ ] Compare quarantine dev/inode to its trusted anchor.
- [ ] Move the prepared registry into quarantine with renameat2(RENAME_NOREPLACE); fsync root and quarantine.
- [ ] Move the exact generation directory into quarantine with renameat2(RENAME_NOREPLACE); fsync root and quarantine.
- [ ] Never promote the uncommitted snapshot to authoritative registry.

## Bounded cleanup
- [ ] Re-open the quarantined generation by dirfd and compare dev/inode.
- [ ] If content is not exactly the expected sidecar, preserve the whole directory; do not recurse.
- [ ] Re-open sidecar with O_NOFOLLOW, verify inode/mode/owner/content and nonblocking exclusive flock.
- [ ] Unlink only that fixed sidecar and fsync generation directory.
- [ ] Treat an empty identity-matched generation directory as an interrupted sidecar-cleanup state; fsync and continue rmdir.
- [ ] rmdir generation and fsync quarantine directory.
- [ ] Re-validate the prepared registry recovery record, then unlink it last and fsync quarantine.

## Evidence boundaries
- [ ] Record each quarantine move, fsync result, identity and errno.
- [ ] Do not sweep an unregistered generation that lacks a matching prepared snapshot.
- [ ] Do not interpret SIGKILL tests as kernel-crash, journal-replay or power-loss evidence.
- [ ] Treat SHA-256 as an unkeyed integrity check, not authentication.
