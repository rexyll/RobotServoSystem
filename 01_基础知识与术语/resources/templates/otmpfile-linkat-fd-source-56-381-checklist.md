# fd-pinned linkat source security checklist — 56.381

## Pin and validate source
- [ ] Use a trusted staging dirfd.
- [ ] Open the source relative to dirfd with O_PATH | O_NOFOLLOW | O_CLOEXEC.
- [ ] fstat the returned descriptor; explicitly require a regular file.
- [ ] Record dev/inode, size, ownership/mode and transaction identity.
- [ ] Do not assume O_PATH | O_NOFOLLOW rejects symlinks: fstat and reject a symlink fd.

## Publish from the pinned fd
- [ ] Ensure /proc/self/fd is mounted and accessible.
- [ ] Use /proc/self/fd/N plus AT_SYMLINK_FOLLOW as linkat oldpath.
- [ ] Verify final dev/inode equals the pinned fd identity.
- [ ] Handle EEXIST without overwriting final.
- [ ] Do not fall back to re-resolving a mutable stage pathname if procfs fd publication is unavailable.

## Cleanup
- [ ] Verify the stage directory entry still refers to the expected inode before unlink.
- [ ] Keep publisher/recovery lock and restrictive directory permissions.
- [ ] fsync final parent after publish; unlink stage only after final verification/sync; fsync stage parent.
