# Checkpoint publisher POSIX ACL + sticky-bit audit — 56.340

## Environment
- OS / kernel:
- Filesystem / mount:
- Python version:
- ACL xattr supported:
- Publisher UID:GID:
- Foreign file owner UID:GID:

## Source and receiver ACLs
| Directory | Owner UID:GID | Sticky bit | Named-user ACL | ACL mask | Effective write | Effective execute |
|---|---|---|---|---|---|---|
| Source | | | | | | |
| Receiver | | | | | | |

## File ownership
- Staging UID:GID:
- Existing target UID:GID:
- Does target exist:
- Publisher owns source entry:
- Publisher owns target entry:
- Publisher owns source directory:
- Publisher owns receiver directory:

## Test matrix
| Scenario | Expected errno/result | Actual | Source unchanged | Target unchanged/absent | Pass/Fail |
|---|---|---|---|---|---|
| Source ACL mask strips execute | EACCES | | | | |
| Receiver ACL mask strips execute | EACCES | | | | |
| Full ACL, sticky source with foreign staging | EPERM | | | | |
| Full ACL, sticky receiver with foreign target | EPERM | | | | |
| Full ACL and sticky owner checks satisfied | Success | | N/A | N/A | |

## Interpretation
- Named ACL entry versus effective rights:
- ACL mask effect:
- Source directory sticky check:
- Receiver directory sticky check:
- Inode identity after successful replace:
- Any ACL xattr or filesystem-specific behavior:

## Scope
Linux local-filesystem POSIX access ACL and sticky-bit semantics only. This does not prove production publisher enforcement or cover default ACL inheritance, NFS/SMB, MAC frameworks, user namespaces, idmapped mounts, Windows DACL, or cross-device fallbacks.
