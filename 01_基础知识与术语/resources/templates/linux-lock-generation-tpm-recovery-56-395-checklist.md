# TPM clear/replacement registry recovery checklist — 56.395

## Classify the TPM event
- [ ] Distinguish TPM2_Startup from TPM2_Clear and from hardware replacement.
- [ ] Record old TPM EK/attestation identity, object Names, NV Index Name and raw counter.
- [ ] Determine key hierarchy (owner/SPS, endorsement/EPS, platform/PPS) and whether the key is persistent.
- [ ] Check the NV Index TPMA_NV_PLATFORMCREATE attribute before assuming it survives TPM2_Clear.
- [ ] Never infer that surviving NV counter means the HMAC key also survived.

## Automatic recovery gate
- [ ] Verify current TPM identity against the authenticated registry binding.
- [ ] Verify the original NV Index Name and expected raw counter value.
- [ ] Verify that the expected HMAC key object is present/loadable and its TPM Name matches.
- [ ] Verify registry HMAC, schema, revision and inventory.
- [ ] If any device identity, key, NV Name or counter check fails, stop automatic recovery.
- [ ] Do not recreate a missing key and reuse an old name as proof of continuity.
- [ ] Do not initialize a new NV counter to a value inferred from registry revision.

## Offline authorized migration
- [ ] Preserve the exact source snapshot and SHA-256 digest.
- [ ] Require an independent recovery authorization bound to old TPM identity, old NV Name/counter, source snapshot digest, new TPM identity, new NV Name/counter, new key Name and recovery epoch.
- [ ] Verify the new TPM identity via EK certificate / attestation or controlled enterprise identity anchor.
- [ ] Require a one-time monotonic recovery epoch to prevent permit replay.
- [ ] Create a new keyed-hash object and new NV anchor; bind to TPM-returned Names and actual raw counter value.
- [ ] Re-seal the authorized snapshot as a new revision under the new trust domain.
- [ ] Preserve old TPM and migration audit metadata; never treat the migration as same-device continuity.

## Fail-closed conditions
- [ ] No recovery authority / permit: preserve snapshot and halt.
- [ ] Snapshot digest or old identity mismatch: reject.
- [ ] New EK/NV/key identity mismatch: reject.
- [ ] Permit epoch reused or skipped: reject.
