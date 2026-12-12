# POSIX output parent directory: component-wise dirfd walk (56.278)

## Why one full-path O_NOFOLLOW open was insufficient

Linux `O_NOFOLLOW` rejects a symlink only when it is the final component of the path passed to that particular open call. Intermediate components remain subject to normal symlink resolution. The Linux manual also explains that `openat()` resolves a relative path against a directory FD, and that a directory FD is a stable reference even if its directory is renamed. See <https://man7.org/linux/man-pages/man2/openat.2.html> and <https://man7.org/linux/man-pages/man2/open.2.html>.

## Production strategy

The production helper starts with a directory FD for `/`. It then opens one component per call, relative to the already-open parent FD, using:

```python
os.open(
    component,
    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
    dir_fd=current_fd,
)
```

Because each call contains only one simple component, O_NOFOLLOW applies to that component. O_DIRECTORY ensures the opened object is a directory. Once the next component has been opened successfully, the previous FD is closed. The resulting final FD is then used by the existing atomic output path for temporary-file creation, stat, replace, directory fsync and cleanup.

## Verification

Run <https://github.com/rexyll/RobotServoSystem/actions/runs/48962004152>:
- Linux: 27 dirfd prototype tests (2 platform-specific skips), ancestor path suite 4/4, formal checkpoint/CLI suite 107/107.
- macOS: 27 dirfd prototype tests (1 platform-specific skip), ancestor path suite 4/4, formal checkpoint/CLI suite 107 total (3 Linux-specific skips; 104 pass).
The formal race test swaps an ancestor directory for a symlink after output-path resolution but before that component is opened. Production fails closed, keeps old output bytes in the displaced directory, and publishes no file or temporary file in the redirected directory.

## Explicit limitations

The production CLI still normalizes the supplied path using `Path.resolve(strict=False)` before walking it. This preserves existing behavior for symlink aliases that exist before resolution, but does not prove safety against a concurrent mutation occurring during the resolution call itself. The walk also does not restrict callers to an application-specific base directory; it only anchors lookup at `/` and rejects symlinks encountered by the component walk. A future policy decision is required before claiming complete path provenance: either reject symlink-containing output paths, accept relative paths under a trusted base directory FD, or design a more explicit trusted path-resolution API.

A pinned parent FD identifies a directory object, not an immutable pathname. The directory may be renamed after it is opened; subsequent dirfd-relative operations continue to refer to that directory object. Path identity rechecks detect some path/object mismatches but do not prevent rename operations by external actors.
