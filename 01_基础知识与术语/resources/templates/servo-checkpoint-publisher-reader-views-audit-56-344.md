# Checkpoint publisher atomic-replace reader snapshot audit — 56.344

## Environment
- OS / kernel:
- Filesystem / mount:
- Python version:
- Reader count:
- Publish count:
- Payload size:
- Test filesystem directory:

## Inode snapshot
| Reader descriptor | Opened before/after replace | fd device/inode | Path device/inode | Expected content generation | Observed |
|---|---|---|---|---|---|
| Old target fd | Before | | | Old | |
| Staging fd | Before | | | New | |
| New path fd | After | | | New | |

## Descriptor metadata
| Descriptor | UID:GID | Mode before | Mode after | Inode stable |
|---|---|---|---|---|
| Old target fd | | | | |
| Staging/published fd | | | | |

## Concurrent reader assertions
- Total reader threads:
- Number of completed snapshots:
- Number of atomic replacements:
- Allowed generation range:
- All payload lengths exact:
- All payload patterns valid:
- All SHA-256 digests valid:
- Mode matches generation:
- fstat before/after same fd matches:
- Any partial or mixed payload:
- Any path/file descriptor identity mismatch:

## Interpretation checklist
- [ ] Open target once and perform fstat/read on the same descriptor.
- [ ] Do not combine unrelated stat(path) and open(path) calls as if they were one snapshot.
- [ ] Confirm old descriptors remain attached to old inode.
- [ ] Confirm a pre-opened staging descriptor remains attached to the published inode.
- [ ] Ensure staging is fully written and closed/flushed as required before rename.
- [ ] Verify payload and metadata before publication.
- [ ] Separate atomic visibility from crash/power-loss durability.

## Scope
Linux local filesystem regular files and same-filesystem os.replace; does not prove production reader implementation, NFS/SMB/FUSE behavior, directory fsync durability, kernel crash recovery or Windows sharing semantics.
