# Checkpoint publisher independent path-stat/open race audit — 56.345

## Environment
- OS / kernel:
- Filesystem / mount:
- Python version:
- Test path:
- Thread/event synchronization details:

## Identity reference
| Object | Device | Inode | Mode | Content generation |
|---|---:|---:|---:|---|
| Old target | | | 0640 | Old |
| Staging | | | 0600 | New |

## Deterministic race matrix
| Scenario | Operation before replace | Operation after replace | Path stat identity | FD identity | FD content | Mixed view? |
|---|---|---|---|---|---|---|
| stat then open | | | | | | |
| open then stat | | | | | | |
| single-fd snapshot | | | | | | |

## Reader snapshot procedure
- [ ] Open target once.
- [ ] Record fstat(fd) identity.
- [ ] Read from the same fd.
- [ ] Record fstat(fd) again.
- [ ] Verify inode identity and content generation are consistent.
- [ ] Treat a separate stat(path) as a separate path observation, not fd metadata.

## Revalidation policy
- Is current-path identity required after the read?
- Does a post-read stat(path) match the opened fd?
- On mismatch, retry, accept the pinned snapshot, or report replacement?
- How is a consistent snapshot distinguished from "the latest current version"?

## Scope
Linux local filesystem regular files and same-directory os.replace with deterministic thread synchronization. This is a test-side semantics check, not proof of production reader implementation; excludes NFS/SMB/FUSE, distributed caches, Windows sharing and crash durability.
