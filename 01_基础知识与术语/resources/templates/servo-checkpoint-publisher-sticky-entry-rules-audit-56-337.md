# Checkpoint publisher sticky source/target entry audit — 56.337

## Environment
- OS / kernel:
- Filesystem and mount:
- Python version:
- Test runner identity:
- `nobody` UID:GID:
- `daemon` UID:GID:
- Receiver owner UID:GID and mode:

## Case matrix

| Case | Source owner | Target | Target owner | Publisher | Expected errno/result | Observed | Source unchanged | Target unchanged/absent | Pass/Fail |
|---|---|---|---|---|---|---|---|---|---|
| Source-owner-only (companion 56.336) | publisher | existing | foreign | publisher | EPERM | | | | |
| Target-owner-only | foreign | existing | publisher | publisher | EPERM | | | | |
| Foreign source, absent target | foreign | absent | — | publisher | EPERM | | | | |
| Publisher source, absent target | publisher | absent | — | publisher | success | | N/A | N/A | |
| Directory-owner exception | foreign | existing | foreign | directory owner | success | | N/A | N/A | |

## Object identity
- Source `st_dev/st_ino` before / after:
- Existing target `st_dev/st_ino` before / after:
- Published target `st_dev/st_ino`:
- Published UID/GID/mode:
- Was the child process actually dropped to the configured UID/GID?
- Was root `CAP_FOWNER` excluded from the rename process?

## Interpretation
- Source directory-entry sticky check:
- Existing target directory-entry sticky check:
- Absent destination behavior:
- Directory-owner exception:
- Any errno or filesystem-specific variation:

## Scope
This is a Linux local-filesystem OS-semantics test, not proof of production publisher enforcement. Do not generalize to NFS/SMB, containers/user namespaces, idmapped mounts, MAC frameworks, or Windows ACL. Do not modify production checkpoint owner/group policy without an explicit design decision.
