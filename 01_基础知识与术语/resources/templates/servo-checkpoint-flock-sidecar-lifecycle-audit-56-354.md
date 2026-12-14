# Linux flock sidecar inode lifecycle audit template

## Environment
- Kernel:
- Distribution:
- Filesystem:
- Python:
- Commit:

## Case evidence

| Case | Old inode dev:ino | New path dev:ino | Old alias remains locked? | New path can obtain EX? | Result |
|---|---|---|---|---|---|
| unlink + recreate | | | | | |
| atomic replace | | | | | |
| same-fs directory rename | | | | | |
| copy + unlink migration | | | | | |

## Lifecycle checks
- [ ] Do all readers and writers resolve the same stable directory and basename?
- [ ] Can any cleanup process unlink or replace the lock file while a holder is active?
- [ ] Can a path be recreated after directory rename or deletion?
- [ ] Does migration preserve inode identity (rename) or create a new inode (copy/unlink)?
- [ ] Are aliases, hard links and permissions handled explicitly?
- [ ] Is any stable lock path anchored to a directory fd or other independently stable object?
- [ ] Have old and new lock domains been tested concurrently?
- [ ] Keep production policy unchanged until explicitly reviewed.

## Evidence boundary
Attach exact CI job, fstat device/inode output, kernel version, filesystem type and test output. Do not infer a general guarantee from one filesystem.
