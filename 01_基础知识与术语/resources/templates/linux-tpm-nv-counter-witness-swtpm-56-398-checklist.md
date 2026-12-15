# TPM NV counter revision-witness checklist — 56.398

## Define and inspect
- [ ] Use an isolated TPM/swtpm instance and fresh state directory.
- [ ] Define an eight-byte NV index with NT=counter.
- [ ] Set TPMA_NV_ORDERLY CLEAR; do not use ORDERLY SET if every successful increment must synchronously update NV.
- [ ] Record TPM NV Index Name and public attributes; bind these to TPM identity outside the raw index handle.
- [ ] Verify with TPM2_NV_ReadPublic that size=8, type=counter and ORDERLY is not set.

## Increment and authorize
- [ ] Advance only with TPM2_NV_Increment; do not use TPM2_NV_Write.
- [ ] Read back the unsigned 64-bit counter and verify exact next value.
- [ ] On authorization failure, verify the value does not advance.
- [ ] Verify increment on an ordinary NV index fails and does not modify its payload.

## Recovery and anti-rollback
- [ ] On orderly Shutdown/Startup and state-preserving simulator restart, verify the counter does not decrease.
- [ ] Verify undefine/redefine does not permit an earlier counter value to repeat.
- [ ] If witness increment succeeds but registry commit fails, do not decrement or recreate the witness; use prepared-envelope recovery.
- [ ] Distinguish swtpm software-state evidence from physical TPM durability, attestation and NV endurance.
