# HMAC key rotation and revocation checklist — 56.394

## Provision K2
- [ ] Create a new TPM keyed-hash object with a new HMAC secret; do not call ObjectChangeAuth and describe it as key rotation.
- [ ] Load the object and record the Name returned by TPM2_Load; bind key ID to that verified Name.
- [ ] Verify K2 is different from K1; register K2 as pending.
- [ ] Keep K1 active until the witness/registry commit is complete.

## Prepare and commit
- [ ] Under namespace guard LOCK_EX, verify the current K1 envelope, revision R, TPM NV Index Name and raw counter C.
- [ ] Create registry R+1 with K2 HMAC, preserving and validating the full generation inventory.
- [ ] Bind the prepared envelope to the same NV Index Name and expected raw counter C+1.
- [ ] fsync prepared envelope and required directories before incrementing the NV witness.
- [ ] Increment once, then read back the same NV Index Name and require exactly C+1.
- [ ] Atomically replace active registry with prepared K2 envelope and fsync root directory.
- [ ] If the increment response is ambiguous, read back the counter; never retry blindly or decrement.

## Crash recovery
- [ ] If witness is still C, keep K1 active and treat K2 prepared as uncommitted.
- [ ] If witness is exactly C+1, verify K2 prepared HMAC, key ID/Name, revision, inventory and generation identities before promoting.
- [ ] If K2 is missing or invalid after witness increment, fail closed; do not sign a replacement with K1.
- [ ] If registry already names K2 but keyring bookkeeping is stale, reconcile key state from the authenticated registry envelope.
- [ ] If witness Name/value is wrong or ahead by more than one, fail closed.

## Retention and revocation
- [ ] After commit, K2 is active and K1 is verify-only; K1 must not sign new snapshots.
- [ ] Keep K1 while any backup, archived registry, offline replica or prepared transaction still needs K1 verification.
- [ ] Revoke only after the documented retention inventory is complete and recovery policy no longer requires K1.
- [ ] Before revocation, migrate or re-sign archives if future verification is required.
- [ ] Do not confuse changing an object's authValue with changing HMAC key material.
