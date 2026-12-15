# Lock namespace generation rotation checklist — 56.387

## Worker entry
- [ ] Open and verify the stable namespace guard through a trusted dirfd.
- [ ] Obtain flock(LOCK_SH) and hold it for the entire checkpoint critical section.
- [ ] Read active-generation manifest only after acquiring the shared guard.
- [ ] Open the named generation directory relative to the trusted root dirfd with O_DIRECTORY | O_NOFOLLOW.
- [ ] Verify directory dev/inode and sidecar lock dev/inode against the manifest.
- [ ] Acquire sidecar flock only after all generation identity checks pass.
- [ ] Release sidecar lock before releasing namespace shared guard.

## Rotation
- [ ] Obtain flock(LOCK_EX) on the same namespace guard inode.
- [ ] Ensure all workers have left the shared-guard critical section.
- [ ] Create a new unique immutable generation directory; never modify active generation in place.
- [ ] Create and fsync sidecar lock, fsync generation directory and root directory.
- [ ] Write a temporary manifest, fsync it, atomically replace active manifest, then fsync root directory.
- [ ] Keep old generation until a separate audited cleanup proves it is no longer active.

## Recovery
- [ ] A generation directory absent from active manifest is an orphan, not an automatic candidate.
- [ ] If manifest-selected directory inode differs, fail closed.
- [ ] If a rotation is interrupted before manifest switch, retain old active generation; inspect orphan separately.
- [ ] Do not claim this syscall-order test proves kernel-crash or power-loss recovery.
