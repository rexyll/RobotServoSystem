# Checkpoint publisher cross-directory sticky-bit audit — 56.338

## Environment
- OS / kernel:
- Filesystem / mount:
- Python version:
- Root test harness:
- Publisher UID:GID:
- Foreign file owner UID:GID:
- Source and receiver share the same filesystem:

## Directory policy
| Directory | Owner UID:GID | Mode | Sticky bit | Write/execute for publisher |
|---|---|---|---|---|
| Source | | | | |
| Receiver | | | | |

## Scenario results
| Case | Staging owner | Existing target owner/state | Expected | Actual | Source object unchanged on denial | Target object unchanged/absent | Pass/Fail |
|---|---|---|---|---|---|---|---|
| Sticky source denies foreign staging move | | absent | EPERM | | | | |
| Sticky receiver denies replacing foreign target | | | EPERM | | | | |
| Sticky receiver allows creation of absent target | | absent | success | | N/A | N/A | |
| Source directory owner exception | | absent | success | | N/A | N/A | |

## Inode/metadata evidence
- Source `st_dev/st_ino` before/after:
- Target `st_dev/st_ino` before/after:
- Published target UID:GID:mode:
- Did publication preserve staging inode identity:
- Was the child process dropped to the intended non-root identity:

## Interpretation
- Source sticky check:
- Destination sticky check:
- Missing destination behavior:
- Source directory-owner exception:
- Same-filesystem condition verified:
- Any unexpected errno:

## Scope
Linux local-filesystem semantics only. This is not proof that production publisher enforces these checks. Do not generalize to NFS/SMB, containers, user namespaces, idmapped mounts, MAC frameworks, Windows ACL, or cross-device move fallbacks.
