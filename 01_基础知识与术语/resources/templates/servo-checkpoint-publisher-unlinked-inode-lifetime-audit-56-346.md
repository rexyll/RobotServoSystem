# Checkpoint publisher post-replace inode lifetime and cleanup audit — 56.346

## Environment
- OS / kernel:
- Filesystem / mount:
- Python version:
- /proc/self/fd mounted:
- Payload size:
- Backup link strategy:

## Old inode identity
- Device/inode:
- UID:GID:
- Mode:
- Initial nlink:
- Initial st_blocks:
- Open descriptor IDs:

## Lifecycle matrix
| Event | target path inode | backup path | old inode nlink | fd remains readable | st_blocks from fd |
|---|---|---|---:|---|---|
| Before replace | | | | | |
| After os.replace | | | | | |
| After backup unlink | | | | | |
| After first reader close | | | | | |
| After last reader close | | | | | |

## Reader checks
- [ ] Existing fd can still fstat after directory entry removal.
- [ ] Existing fd can still read exact old bytes.
- [ ] New target path resolves to the new inode.
- [ ] /proc/self/fd/N deleted marker observed while unlinked inode remains open.
- [ ] One fd close does not invalidate other readers.
- [ ] Proc fd entry disappears after its descriptor closes.

## Space reclamation interpretation
- Is old inode link count zero?
- Are any open descriptors or mmap references still alive?
- Are backup hard links still present?
- st_blocks while fd open:
- statvfs observations (diagnostic only):
- Filesystem snapshot/reflink/delayed allocation notes:
- Is physical block reclamation actually measured, or only inferred as eligible after final reference?

## Scope
Linux local filesystem, regular files, hard links, open descriptors and same-filesystem replace/unlink. No exact portable statvfs reclamation assertion; excludes mmap, NFS/SMB/FUSE, reflink/snapshots, crash/power-loss and Windows sharing.
