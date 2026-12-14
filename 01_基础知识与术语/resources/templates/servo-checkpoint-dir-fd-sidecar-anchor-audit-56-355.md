# Linux dir_fd sidecar anchor audit template

## Environment
- Kernel:
- Distribution / filesystem:
- Python:
- Commit:
- Required os.supports_dir_fd entries:

## Anchor matrix

| Scenario | Directory fd dev:ino | Sidecar fd dev:ino | Pathname dev:ino | Probe result | Pass |
|---|---|---|---|---|---|
| Parent directory rename | | | | | |
| Old path replaced with symlink | | | | | |
| Absolute path supplied with dir_fd | | | | | |
| Sidecar unlink/recreate under same dir_fd | | | | | |

## Checklist
- [ ] Relative basename used with dir_fd for anchored openat-style resolution.
- [ ] Absolute path behavior recorded separately; dir_fd is ignored.
- [ ] Directory rename preserves the directory object held by dirfd.
- [ ] Child process receives the intended fd explicitly (pass_fds or another controlled fd-transfer mechanism).
- [ ] Sidecar file lifecycle remains separately controlled; directory fd does not pin child inode.
- [ ] Each Python function is checked against os.supports_dir_fd.
- [ ] Unix-only/platform limitations are recorded.
- [ ] No production lock protocol is changed based only on this experiment.

## Evidence
Attach exact CI job, fstat/stat device and inode values, lock probe results, kernel, filesystem and Python version.
