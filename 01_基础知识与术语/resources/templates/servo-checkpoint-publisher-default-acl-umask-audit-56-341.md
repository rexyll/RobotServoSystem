# Checkpoint publisher default-ACL / umask / staging-location audit — 56.341

## Environment
- OS / kernel:
- Filesystem / mount:
- Python version:
- POSIX ACL xattr supported:
- Publisher UID:GID:
- Named ACL reader UID:GID:

## Directory ACL state
| Directory | Owner UID:GID | Access ACL | Default ACL present | Default ACL entries | Access ACL mask |
|---|---|---|---|---|---|
| Receiver | | | | | |
| External staging directory | | | | | |

## File creation inputs and results
| Scenario | Creation directory | Requested mode | Process umask | Observed mode | Inherited access ACL | Actual reader access |
|---|---|---:|---:|---:|---|---|
| Internal staging | | | | | | |
| Internal staging, restricted mode | | | | | | |
| External staging | | | | | | |

## Publish identity
- Staging device/inode before rename:
- Target device/inode after rename:
- Staging UID:GID/mode before rename:
- Target UID:GID/mode after rename:
- Target access ACL before/after:
- Was the destination default ACL incorrectly assumed to be applied during rename?

## Interpretation checklist
- [ ] Checked parent default ACL at the time the staging inode was created.
- [ ] Recorded the exact mode argument passed to open(O_CREAT).
- [ ] Recorded the process umask in the creating process.
- [ ] Checked resulting stat mode and access ACL mask.
- [ ] Tested effective access as a distinct named ACL user.
- [ ] Compared staging ACL before rename with target ACL after rename.
- [ ] Distinguished same-receiver-directory staging from external staging.

## Scope
Linux local-filesystem POSIX access/default ACL, ACL mask, process umask, creation mode and same-filesystem rename only. This is a test-side audit, not proof of production publisher behavior; it does not cover NFS/SMB, MAC frameworks, user namespaces, idmapped mounts, EXDEV, Windows DACL or power-loss durability.
