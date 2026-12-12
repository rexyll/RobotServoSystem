# POSIX output parent ancestor-symlink threat model (56.277)

Research date: 2026-12-12

## Current production sequence

The current `_write_output_atomic_dirfd` resolves the supplied output path and opens the final parent-directory path with `O_NOFOLLOW`. It then compares `fstat(parent_fd)` with a path-based `stat(parent_path)`.

This pins the final opened directory object after open, but it does not guarantee that all earlier path components were traversed without symlinks.

## Deterministic reproduction

Script: `resources/tools/test_servo_output_parent_ancestor_symlink.py`

The test computes a canonical parent path, then swaps an ancestor directory for a symlink immediately before the production writer opens the parent path. The final parent path component is still a regular directory, so O_NOFOLLOW on that final component does not stop traversal through the newly inserted ancestor symlink. Path-based stat follows the same symlink and reports the same redirected directory object that was opened. The output therefore lands in the redirected directory, not the original displaced directory object.

This reproduces an ancestor path-redirection gap in the current production writer. It does not mean the later dirfd-relative temp/replace/unlink sequence is path-based; once the wrong parent FD has been acquired, those operations are consistently anchored to that wrong directory object.

## Component-walk prototype

`_open_absolute_directory_without_symlink_components` starts from an FD for `/` and opens each component relative to the currently pinned parent FD using:

- `O_RDONLY`
- `O_DIRECTORY`
- `O_NOFOLLOW`
- `dir_fd=parent_fd`

The previous FD is closed only after the next component has been opened successfully. Deterministic tests on Linux and macOS confirm:
- a normal canonical directory chain opens successfully;
- a static intermediate symlink is refused;
- replacing an intermediate component with a symlink after path resolution is refused by the component open.

## Potential remediation

- Choose a trusted starting directory/anchor FD.
- Resolve/validate the intended output path relative to that anchor.
- Walk every directory component with dirfd-relative `open(O_DIRECTORY|O_NOFOLLOW)`; never re-resolve the entire absolute path after the walk starts.
- Keep the final directory FD and perform all output entry operations relative to it.
- Treat permission/ownership/ACL checks separately from symlink resolution; do not assume path-stat comparisons are a substitute for per-component nofollow opening.
- On Linux, evaluate `openat2(RESOLVE_NO_SYMLINKS)` as a single syscall that constrains all path components. A component-walk implementation remains the portable POSIX candidate for platforms without openat2.

## Evidence and limits

Final POSIX CI Run 48951137724:
- Linux: existing directory-FD prototype 27 tests, 2 platform skips; ancestor path suite 4/4 passed.
- macOS: existing directory-FD prototype 27 tests, 1 platform skip; ancestor path suite 4/4 passed.

No production code was modified in this task. Mount points, ACL changes, concurrent permission changes, NFS/SMB and hostile same-UID/root actors remain outside this prototype.
