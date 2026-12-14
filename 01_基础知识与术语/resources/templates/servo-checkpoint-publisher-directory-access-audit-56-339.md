# Checkpoint publisher directory access and sticky-bit audit — 56.339

## Environment
- OS / kernel:
- Filesystem / mount:
- Python version:
- Root test harness:
- Publisher UID:GID:
- Source directory owner/mode:
- Receiver directory owner/mode:

## Directory permission matrix
| Case | Source mode | Receiver mode | Expected | Actual errno/result | Source identity unchanged | Target identity unchanged | Pass/Fail |
|---|---:|---:|---|---|---|---|---|
| Source missing write | 0555 | 0777 | EACCES | | | | |
| Source missing execute | 0666 | 0777 | EACCES | | | | |
| Receiver missing write | 0777 | 0555 | EACCES | | | | |
| Receiver missing execute | 0777 | 0666 | EACCES | | | | |
| Both no read; sticky + write + execute | 01333 | 01333 | Success | | N/A | N/A | |

## Inode evidence
- Source device/inode before/after:
- Target device/inode before/after:
- Published target matches staging inode:
- Publisher child UID/GID:
- Supplementary groups cleared:
- Source/receiver same filesystem:

## Interpretation
- Source directory write requirement:
- Source directory execute/search requirement:
- Receiver directory write requirement:
- Receiver directory execute/search requirement:
- Read permission needed for known basenames:
- Sticky owner checks also satisfied:
- ACL/MAC layers present:

## Scope
Linux local-filesystem semantics only. The audit does not prove production publisher enforcement. It does not establish that directory contents can be listed without read permission, nor cover NFS/SMB, user namespaces, idmapped mounts, Windows ACL, or cross-device fallbacks.
