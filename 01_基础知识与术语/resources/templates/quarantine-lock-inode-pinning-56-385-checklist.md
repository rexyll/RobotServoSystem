# Sidecar flock inode anchoring checklist — 56.385

## Lock provisioning
- [ ] Create the sidecar lock once in a protected directory owned by the service.
- [ ] Do not unlink/recreate the lock file while workers may be active.
- [ ] Store or otherwise establish a trusted dev/inode identity for the active lock object.
- [ ] Restrict parent directory rename/unlink permissions.

## Worker open and lock
- [ ] Open via a fixed lock dirfd with O_RDWR | O_CLOEXEC | O_NOFOLLOW.
- [ ] fstat the exact fd that will be passed to flock.
- [ ] Require a regular file and expected owner/mode.
- [ ] Compare fstat dev/inode against the trusted lock identity.
- [ ] On mismatch, close and fail closed; do not flock the replacement inode.
- [ ] Call flock(LOCK_EX) on this same verified fd and keep it open throughout the critical section.

## Replacement handling
- [ ] Remember O_NOFOLLOW rejects symlinks but not replacement by another regular inode.
- [ ] If the pathname changes after open, the already-open fd remains pinned to the old inode.
- [ ] New workers must independently verify the pathname still resolves to the anchored inode.
- [ ] Treat flock as advisory; every publisher/recovery/cleanup actor must participate.
