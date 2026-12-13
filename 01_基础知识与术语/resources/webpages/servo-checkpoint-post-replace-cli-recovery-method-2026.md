# Servo checkpoint post-replace CLI recovery — method (2026)

## Purpose

Validate a fresh CLI process after the final checkpoint save has successfully replaced the target basename but parent-directory fsync reports EIO. The procedure distinguishes the process exit status, the visible checkpoint commit state, and crash-durability confirmation.

## Production path

The production POSIX dirfd save sequence writes and syncs a temporary regular file, checks the pinned parent and target identity, performs dirfd-relative `os.replace()`, then syncs a duplicate of the pinned parent directory. An exception at the final sync occurs after the target basename has changed.

The CLI writes its final COMPLETED checkpoint before publishing the result JSON. Therefore, a post-replace directory-sync failure can produce a nonzero first-process exit while leaving a visible COMPLETED checkpoint and no output file.

## Test procedure

Run `test_checkpoint_directory_fsync_failure_leaves_visible_commit_and_cli_can_resume` from `resources/tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`.

1. Create an isolated temporary workspace and synthetic bootstrap input.
2. Use a subprocess-local `sitecustomize` wrapper to raise `OSError(EIO)` when syncing a directory while the checkpoint file is already marked COMPLETED.
3. Run the regular CLI with persistent checkpoint and output paths.
4. Require nonzero exit, visible COMPLETED checkpoint, absent output JSON, and no checkpoint temporary file.
5. Snapshot the complete `replicate_cache` object and the total number of nested `attempt_records`.
6. Reacquire the production checkpoint lock in the parent process to verify that the failed child released it.
7. Disable injection and execute the same CLI command in a second Python process.
8. Require successful exit, `resumed_existing_checkpoint=true`, final `resume_count=1`, and final status COMPLETED.
9. Compare the entire recovered `replicate_cache` with the pre-recovery snapshot; require exact JSON-object equality and unchanged attempt-record count. Require the output's `bootstrap_replicates_reused` metric to be positive.

## Acceptance interpretation

- First-process nonzero exit is not proof of no checkpoint commit.
- A visible COMPLETED target after the post-replace exception is eligible for recovery only after the production loader validates its format/version, integrity digest, run definition, source fingerprint, environment and run parameters.
- The next process transitions the loaded state to IN_PROGRESS in memory, increments resume_count, saves the resumed state, reuses existing cache, writes COMPLETED again and then publishes the result.
- Exact cache equality and unchanged attempt records show this test did not recompute or append already persisted bootstrap attempts.
- The successful second process does not retroactively prove that the first directory entry had survived a sudden power loss. That requires a separate crash/power-failure durability test on a characterized storage stack.

## Evidence limitations

This is deterministic userspace EIO injection on hosted POSIX runners. It does not simulate SIGKILL, kernel panic, host reset, power loss, controller cache loss, network filesystems, Windows native HANDLE persistence or physical servo motion. Cache-level idempotency does not guarantee exactly-once behavior for arbitrary external side effects.
