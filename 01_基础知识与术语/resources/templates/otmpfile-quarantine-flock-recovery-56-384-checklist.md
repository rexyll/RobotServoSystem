# Quarantine recovery flock checklist — 56.384

## Lock identity and acquisition
- [ ] Use a protected lock directory and stable sidecar lock inode.
- [ ] Open relative to a trusted dirfd with O_NOFOLLOW and O_CLOEXEC.
- [ ] Verify lock file type, owner, mode and expected dev/inode; O_NOFOLLOW alone does not prevent replacement by another regular file.
- [ ] Each worker opens the same lock file object and obtains flock(LOCK_EX).
- [ ] Treat flock as advisory: every publisher/recovery/cleanup actor must participate.

## Critical section
- [ ] After lock acquisition, re-read final, quarantine and staging paths; do not reuse pre-lock stat results.
- [ ] Verify final and quarantine identities, sizes, hashes and generation.
- [ ] Perform directory fsync and unlink only while holding the lock.
- [ ] A second worker that acquires after cleanup must observe both names absent and return ALREADY_CLEANED.
- [ ] Preserve duplicate stage aliases and identity conflicts for explicit reconciliation.

## Abnormal termination
- [ ] Do not use lock-file existence, PID or mtime as proof a lock remains held.
- [ ] Rely on kernel flock release when the last lock fd closes after process termination.
- [ ] Reopen the same lock inode and acquire LOCK_EX; do not unlink the lock file to release it.
- [ ] Do not generalize local flock semantics to NFS or distributed hosts without separate verification.
