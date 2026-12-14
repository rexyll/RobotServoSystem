# Checkpoint publisher metadata normalization and rename-failure-window audit — 56.343

## Environment
- OS / kernel:
- Filesystem / mount:
- Python version:
- Publisher UID:GID:
- Foreign group/ACL owner UID:GID:
- Receiver directory owner/mode:

## Staging and target identity
| Object | Path | Device/inode | UID:GID | Mode | Access ACL |
|---|---|---|---|---|---|
| Staging before normalization | | | | | |
| Old target | | | | | |
| Published target | | | | | |

## Operation order and outcome
| Operation | Before or after rename | Actor UID:GID | Requested change | Result / errno | Was new target already visible? |
|---|---|---|---|---|---|
| fchown/chgrp | | | | | |
| fchmod/chmod | | | | | |
| setxattr/fsetxattr ACL | | | | | |
| os.replace | | | | | |

## Failure-window checks
- [ ] On pre-rename failure, old target content and inode remain unchanged.
- [ ] On pre-rename failure, staging name and inode remain available for cleanup/retry.
- [ ] On post-rename failure, target already refers to staging inode.
- [ ] On post-rename failure, old target is not assumed to be automatically restored.
- [ ] Check UID/GID/mode/access ACL after each successful metadata operation.
- [ ] Check whether chown cleared setuid/setgid bits.
- [ ] Check whether chmod changed ACL mask and named-user effective rights.
- [ ] Re-read final stat and ACL before declaring normalization complete.

## Recommended audit order
1. Define target UID/GID policy.
2. Apply owner/group changes.
3. Apply intended mode bits.
4. Apply intended POSIX access ACL.
5. Read back and validate stat + ACL + effective access.
6. Publish by same-filesystem atomic rename.
7. Confirm published inode identity and required metadata.
8. If post-rename repair is used, record partial-published state and explicit recovery handling.

## Scope
Linux local-filesystem test model for regular files, chown/chmod, POSIX access ACL and same-filesystem rename. Does not prove production publisher behavior or cover power loss, NFS/SMB, MAC, user namespaces, idmapped mounts, EXDEV, Windows DACL or file capabilities.
