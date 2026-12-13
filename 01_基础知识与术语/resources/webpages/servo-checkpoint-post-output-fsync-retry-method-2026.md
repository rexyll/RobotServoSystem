# Servo checkpoint post-output-fsync retry — method (2026)

## Purpose

Exercise the window after the CLI has saved a COMPLETED checkpoint and atomically replaced the result JSON basename, but before the result parent-directory sync can be confirmed.

The test distinguishes:
- process exit code;
- whether the output basename is visible;
- whether the completed checkpoint remains recoverable;
- whether a new process reuses the completed cache;
- whether the business result is semantically unchanged even though process metadata changes.

## Production sequence

The CLI first saves the completed checkpoint. It then serializes the result and calls `_write_output_atomic()`.

On POSIX, output publication writes a private temporary file in the pinned parent directory, fsyncs the file, checks parent/target identity, calls dirfd-relative `os.replace()`, syncs the parent directory and checks the parent path again.

An error from the parent-directory fsync occurs after `os.replace()`. The output target may therefore already be visible when the CLI exits nonzero.

## Test procedure

Run `test_cli_output_directory_fsync_failure_releases_lock_and_completed_checkpoint_can_retry` in `resources/tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`.

1. Launch the normal CLI in an isolated child process with a synthetic bootstrap input, a persistent checkpoint and an output path.
2. Wrap `os.fsync()` in the child process. When the output basename is visible and the descriptor is a directory, inject `OSError(EIO)`.
3. Require nonzero exit, visible result JSON, result metadata `status=COMPLETED`, visible checkpoint `status=COMPLETED` and `resume_count=0`.
4. Confirm that the first process performed bootstrap simulations and left no result temp file.
5. Reacquire the checkpoint lock and ensure the checkpoint bytes did not change.
6. Disable the injection and launch a second independent CLI process with identical input/checkpoint/output arguments.
7. Require exit 0, `resumed_existing_checkpoint=true`, `resume_count=1`, final COMPLETED status and a published result file.
8. Assert that the second process did not create a simulation counter file.
9. Compare the entire `replicate_cache` object and attempt-record count against the first completed checkpoint.
10. Compare a stable result projection that excludes `elapsed_seconds` and `bootstrap_replicate_cache_metrics`; require the remaining business result to be exactly equal.
11. Require that the raw JSON bytes differ because resume metadata correctly reflects the new process, and require zero leftover temp files.

## Interpretation

- A nonzero first-process exit after output replace is not evidence that the output was absent.
- A visible result after failed directory fsync has unconfirmed directory-entry crash durability.
- The completed checkpoint remains the recovery authority. A fresh process validates it, reuses its cached work and atomically republishes the result.
- Exact cache equality plus no simulation calls proves that already persisted bootstrap simulations were not repeated in this test.
- Semantic result equality deliberately excludes per-run elapsed time and cache hit/reuse diagnostics. These operational fields can change on a retry.
- Resume metadata differences are expected and should not be treated as business-result drift.

## macOS path canonicalization note

The CLI canonicalizes checkpoint paths with `Path.resolve()`. macOS temporary directories may be accessed through `/var/folders/...` while the resolved path is `/private/var/folders/...`. Test expectations must compare the resolved path rather than the pre-resolution string. This is a test-path correction, not a production checkpoint change.

## Limits

This procedure injects a userspace EIO on hosted POSIX runners. It does not simulate process kill, kernel panic, host reset, power loss, storage-controller cache loss or physical media failure. It does not certify NFS/SMB, distributed filesystems, Windows native HANDLE result publication or physical servo behavior. Cache reuse does not provide exactly-once semantics for arbitrary external side effects.
