# Servo checkpoint atomic-save fault matrix — method (2026)

## Scope

This procedure injects one controlled EIO into the production POSIX dir_fd checkpoint save path and then validates the checkpoint visible at the target basename. The matrix distinguishes failures before atomic replacement from a failure after replacement but before parent-directory synchronization.

The runner uses the same _checkpoint_lock(), _load_or_create_checkpoint() and _save_checkpoint_atomic() functions as the CLI. No production save/load implementation, checkpoint schema, lock protocol or durability policy is modified.

## Baseline and repeatability

For each independent scenario:

1. Create a private temporary directory and acquire the production checkpoint sidecar lock.
2. Create a fresh checkpoint with the production loader and persist it successfully as the old version.
3. Read and retain the exact old checkpoint bytes.
4. Change only the checkpoint resume_count marker in a deep copy, then attempt to save it through production _save_checkpoint_atomic().
5. For fault scenarios, inject exactly one OSError(EIO) at the named operation.
6. Inspect the target basename, integrity SHA-256, remaining temporary files, and then call the production loader to prove that the visible checkpoint can be resumed.

The none scenario is a successful control save. Each scenario uses a separate temporary directory. The configured durability mode is os-fsync.

## Injection stages

| Stage | Injected operation | Expected target state |
|---|---|---|
| temporary_create | Raise EIO when opening the randomized temporary basename relative to the pinned parent FD | Old checkpoint remains byte-for-byte identical; no temp file |
| temporary_partial_write | Write 17 bytes, then raise EIO on the next temporary-file write | Old checkpoint remains byte-for-byte identical; temp file cleaned |
| temporary_file_sync | Raise EIO when syncing the completed temporary regular file | Old checkpoint remains byte-for-byte identical; temp file cleaned |
| replace | Raise EIO at os.replace after temp write, file sync and close | Old checkpoint remains byte-for-byte identical; temp file cleaned |
| parent_directory_sync | Allow temp sync and os.replace, then raise EIO while syncing the pinned parent directory | New checkpoint is visible and integrity-valid; replacement has happened; directory-entry crash durability is unconfirmed |

## Interpretation rules

- Before replace: the old target remains the authoritative visible checkpoint. A failed save is not a commit. The harness verifies exact old bytes and successful reload.
- After replace, before successful parent-directory sync: the new target basename is already visible. The function reports an error, but the result must not be interpreted as “nothing was written”. The harness checks the new marker and integrity, then reloads it. This is a visible commit with durability still unconfirmed.
- After successful parent-directory sync: the control scenario validates the normal successful path.
- Temporary-file cleanup is checked independently from target preservation. A clean target does not by itself prove cleanup succeeded.

The resume count returned by the loader is one greater than the on-disk marker because loading an existing checkpoint increments the in-memory resume_count; the loader does not itself rewrite the file in this test.

## Limits

This is controlled userspace exception injection on a GitHub-hosted POSIX local filesystem. It is not SIGKILL, kernel panic, power loss, controller-cache failure or a hardware durability test. It does not certify NFS/SMB, distributed filesystems, unusual mount options, storage firmware, Windows native HANDLE checkpointing or physical motor behavior.

Elapsed time is recorded only as diagnostic metadata; one sample per stage is not a performance benchmark.
