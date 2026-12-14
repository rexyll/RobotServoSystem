# Reference: Linux openat(2) and Python dir_fd support

## Linux openat(2)
- Title: open(2) — Linux manual page
- URL: https://www.man7.org/linux/man-pages/man2/openat.2.html
- Accessed: 2026-12-14

Relevant documented behavior (paraphrased):
- Relative paths are interpreted relative to the directory referred to by dirfd.
- Absolute paths ignore dirfd.
- A directory fd is a stable reference to the directory even if the directory is renamed.
- openat() can avoid pathname-prefix races caused by components such as parent directories or symlinks being changed concurrently.

Relevant source sections: openat() description and NOTES, including the documented dirfd resolution rules and stable-directory-reference rationale.

## Python os module
- Title: os — Miscellaneous operating system interfaces
- URL: https://docs.python.org/3/library/os.html
- Accessed: 2026-12-14

Relevant documented behavior:
- If dir_fd is not None, path should be relative and is resolved from the directory fd; absolute paths ignore dir_fd.
- Python exposes os.supports_dir_fd to determine which individual functions accept a directory fd.
- dir_fd parameters currently work on Unix platforms, not Windows.

## Project interpretation boundary
The Linux manual documents directory-fd anchoring; the repository test validates the behavior of Python os.open(dir_fd=...) on the tested Linux runner. The separate unlink/recreate test demonstrates that the directory fd does not itself pin a child sidecar inode. This is an experiment-backed distinction, not a production implementation claim.
