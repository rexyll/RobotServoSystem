# Lock directory dirfd anchoring checklist — 56.386

## Trusted hierarchy
- [ ] Start from a trusted higher-level directory fd; do not treat an unchecked pathname as the trust root.
- [ ] Record the parent directory dev/inode identity for the lifecycle in which the fd is used.
- [ ] Keep parent dirfd open while resolving the lock directory and sidecar file.

## Lock directory
- [ ] Use openat(parentfd, lock_dir_name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC).
- [ ] fstat the returned fd and require directory type, expected dev/inode, owner and controlled permissions.
- [ ] Reject symlink, missing or substituted directory paths.
- [ ] Never resolve the lock directory pathname again after acquiring the verified dirfd.

## Sidecar lock
- [ ] Open sidecar relative to the verified lockdirfd with O_RDWR | O_NOFOLLOW | O_CLOEXEC.
- [ ] fstat and compare regular-file type, owner/mode and expected lock inode.
- [ ] Call flock on the same verified fd; do not close/reopen by pathname between check and lock.
- [ ] Keep both parent and lock directory fds alive through the critical section.

## Lifecycle boundary
- [ ] Define how the higher-level anchor is established after service restart.
- [ ] Do not treat dev/inode numbers as permanent UUIDs across arbitrary filesystem recreation.
- [ ] Protect directory rename/unlink permissions; dirfd anchoring complements, not replaces, access control.
