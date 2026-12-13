# Servo CLI checkpoint/output publication state matrix — method (2026)

## Purpose

Combine the repository's existing checkpoint-completion and result-output fault tests into a stage-based consumer acceptance guide. The method deliberately does not claim a single atomic transaction across the checkpoint file and output JSON.

## State classification

- **S0 — killed before output publication:** the COMPLETED checkpoint exists; output publication has not started.
- **S1 — output temp-file fsync fails:** replace has not occurred; a previous committed output remains byte-for-byte unchanged.
- **S2 — output replace fails:** replace has not occurred; the previous output and its permission mode remain unchanged.
- **S3 — output parent-directory fsync fails after replace:** new output is visible; directory-entry crash durability is unconfirmed; CLI reports an error.
- **S4 — output directory fsync succeeded but close boundary reports an error:** new output is visible and the test records a successful fsync, but the CLI still reports an error.
- **S5 — parent directory is moved during temp sync:** the pre-publication path verification aborts; the original output remains in the displaced directory and the recreated requested path stays empty.
- **S6 — parent directory is moved after the final pre-replace check:** the pinned directory FD receives the replacement; the expected path no longer refers to that directory, so final path verification reports an error.
- **S7 — target is replaced by a concurrent writer after the final stat:** the final replace can overwrite that concurrent basename; last writer wins, so the stat check is not compare-and-swap.

## Evidence collection

The matrix maps these cases to existing regression tests in `resources/tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`. CLI integration evidence is distinguished from helper-level fault injection, SIGKILL coverage and architecture-level code review.

## Consumer acceptance

1. A nonzero CLI exit does not determine whether the requested output path contains old, new or no result.
2. Checkpoint COMPLETED does not prove that the result file was published.
3. After an error, inspect the checkpoint and output path, then retry the same completed checkpoint when the run definition is validated.
4. A retry from the tested COMPLETED checkpoint reuses cached replicate outcomes rather than rerunning simulations.
5. Use unique per-run output paths when historical result retention matters. Shared output paths are subject to last-writer-wins and do not acquire an output-level lock merely because each checkpoint has its own sidecar lock.

## Limits

The matrix does not simulate real power loss, kernel panic, storage firmware failure or all filesystems. POSIX dirfd results do not certify the Windows path-based output writer. Distinct-checkpoint shared-output concurrency conclusions include code review findings, not a new stress test.
