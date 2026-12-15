# Lock-generation authenticated registry checklist — 56.393

## Authenticated envelope
- [ ] Canonicalize the complete registry snapshot with deterministic serialization.
- [ ] Reject duplicate JSON keys, NaN/Infinity and non-canonical encodings.
- [ ] HMAC must cover envelope version, algorithm, key ID, witness binding and every registry field.
- [ ] Use domain separation specific to the RobotServoSystem registry purpose.
- [ ] Compare tags with a constant-time comparison helper.
- [ ] Verify schema and exact field sets before accepting data.

## Key provider / TPM
- [ ] Keep the HMAC secret outside the writable registry directory.
- [ ] Bind key ID to a trusted TPM keyed-hash object Name or other protected provider identity.
- [ ] TPM key object must have sign set and restricted clear for TPM2_HMAC / HMAC sequence use.
- [ ] Restrict HMAC object authorization; do not assume TPM presence alone prevents a privileged host process from invoking it.
- [ ] For large payloads use TPM2_HMAC_Start, TPM2_SequenceUpdate chunks no larger than 1024 octets for a portable lower-bound profile, then TPM2_SequenceComplete.
- [ ] If TPM sequence state is lost, restart the complete MAC operation; never publish a partial tag.

## Witness and recovery
- [ ] Authenticate the TPM NV Index Name, raw counter value and counter policy as part of the envelope.
- [ ] Compare the actual NV Index Name as well as raw counter value.
- [ ] HMAC-authenticate prepared snapshots before witness increment.
- [ ] Increment the monotonic witness only after prepared data and required directories are synced.
- [ ] Promote only an authenticated exact-next snapshot when witness is exactly one step ahead.
- [ ] Never decrement/reset the witness to reconcile a disk snapshot.
- [ ] Remember that an old valid HMAC envelope can be replayed; only the external monotonic witness detects revision rollback.

## Evidence limits
- [ ] Treat a file-backed key as a test double, not secure key storage.
- [ ] Treat Python chunked HMAC equivalence as an application model, not a TPM hardware test.
- [ ] Record TPM provisioning, authorization, key rotation, clear/replacement and NV endurance as separate deployment work.
