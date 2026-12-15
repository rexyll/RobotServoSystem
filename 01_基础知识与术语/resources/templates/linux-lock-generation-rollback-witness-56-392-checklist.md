# Lock-generation monotonic witness checklist — 56.392

## Provisioning and identity
- [ ] Define a TPM NV counter index with the required authorization policy.
- [ ] Pin and verify the TPM NV Index Name from TPM2_NV_ReadPublic.
- [ ] Use TPMA_NV_COUNTER and select TPMA_NV_ORDERLY=CLEAR for exact per-commit increments.
- [ ] Do not assume the raw first counter value is 0 or 1; read and record it after provisioning.
- [ ] Store the NV Index Name and last observed raw counter value in the protected registry v3 witness binding.
- [ ] Define behavior for TPM replacement, clear, undefine, ownership changes and unavailable NV storage.

## Commit
- [ ] Hold namespace guard LOCK_EX.
- [ ] Verify registry revision R, pinned NV Index Name and current raw counter C.
- [ ] Prepare the complete next generation and registry snapshot with expected witness value C+1.
- [ ] fsync prepared data, generation directory and root directory before incrementing the TPM counter.
- [ ] Call TPM2_NV_Increment exactly once; on ambiguous command result, read the counter to reconcile.
- [ ] Continue only if the same pinned NV Name reports exactly C+1.
- [ ] Atomically replace registry with the prepared snapshot and fsync root directory.
- [ ] Never decrement/reset the TPM witness to reconcile a disk mismatch.

## Recovery
- [ ] Read current registry witness checkpoint and actual TPM counter under the same exclusive namespace lock.
- [ ] If equal, validate normal state; a prepared R+1 snapshot is still uncommitted and must not be promoted.
- [ ] If actual TPM counter is exactly one ahead, require one matching prepared snapshot with the exact next generation/inventory.
- [ ] If the matching prepared snapshot exists and validates, complete replace + fsync root.
- [ ] If prepared snapshot is absent, corrupt, ambiguous or wrong identity, fail closed.
- [ ] If registry checkpoint is ahead, actual TPM counter regresses, NV Name differs or counter gap is unexplained, fail closed.

## Security limits
- [ ] Treat the monotonic witness as anti-rollback for revision only, not content authentication.
- [ ] Add MAC/signature protection if same-revision content authenticity is required.
- [ ] Treat a file-backed witness as a test double only; it can be rolled back with a disk image.
- [ ] If TPMA_NV_ORDERLY is set, implement separate high-water reconciliation for MAX_ORDERLY_COUNT jumps; do not use strict C+1 matching.
