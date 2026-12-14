# Checkpoint publisher setgid + default-ACL + staging-GID audit — 56.342

## Environment
- OS / kernel:
- Filesystem / mount:
- Python version:
- POSIX ACL xattrs supported:
- Publisher UID:GID:
- Independent reader UID:GID:
- Receiver directory UID:GID:

## Directory metadata
| Directory | UID:GID | Mode incl. setgid | Access ACL | Default ACL | Intended creator |
|---|---|---|---|---|---|
| Receiver | | | | | |
| Staging source | | | | | |

## Staging metadata before publish
| Scenario | Staging parent GID | Parent setgid | Parent default ACL | Requested mode | Umask | Staging UID:GID:mode | Access ACL |
|---|---|---|---|---|---|---|---|
| Internal receiver staging | | | | | | | |
| External ordinary source | | | | | | | |
| External setgid source | | | | | | | |

## Publish comparison
| Field | Before rename (staging) | After rename (target) | Changed? |
|---|---|---|---|
| Device/inode | | | |
| UID:GID | | | |
| Mode | | | |
| Access ACL | | | |
| Reader effective access | | | |

## Effective access checks
- Reader identity and primary/supplementary groups:
- Read result / errno:
- Write result / errno:
- ACL group-object permission:
- ACL mask:
- Which directory supplied staging GID:

## Interpretation checklist
- [ ] Record the staging parent directory GID and setgid bit.
- [ ] Record receiver directory GID and setgid bit.
- [ ] Record default ACL before creating staging.
- [ ] Record requested creation mode and process umask.
- [ ] Verify actual staging GID/mode/access ACL before rename.
- [ ] Compare target inode/UID/GID/mode/access ACL after rename.
- [ ] Test as a distinct group member, not root.
- [ ] Do not assume receiver setgid/default ACL rewrites an existing inode.

## Scope
Linux local filesystem, regular files, setgid directories, POSIX access/default ACL and same-filesystem rename. Test-side audit only; no claim about production publisher behavior or NFS/SMB, MAC frameworks, user namespaces, idmapped mounts, EXDEV or Windows DACL.
