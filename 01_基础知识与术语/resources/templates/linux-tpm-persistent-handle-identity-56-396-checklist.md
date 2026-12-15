# TPM persistent handle identity and restart recovery checklist — 56.396

## Registry trust record
- [ ] Store TPM device identity from an independently validated EK/attestation enrollment.
- [ ] Store NV Index Name and actual raw witness value separately from TPM device identity.
- [ ] Store the TPM-returned object Name and Qualified Name, plus expected public-area attributes/hierarchy.
- [ ] Store persistent handle only as a locator, never as the sole object identity.

## Startup reconciliation
- [ ] After TPM2_Startup, discard cached transient handles and reload/reacquire contexts as required.
- [ ] Enumerate current persistent handles with TPM GetCapability.
- [ ] Call TPM2_ReadPublic and compare TPM-returned Name, Qualified Name, public area and hierarchy to the authenticated record.
- [ ] If exactly one matching object moved to a new handle, update only the locator in a new authenticated/monotonic registry revision.
- [ ] If the old handle now references a different Name, report HANDLE_REUSED; do not use or evict the object.
- [ ] If no object matches, report KEY_OBJECT_MISSING and fail closed.
- [ ] If more than one object matches, report ambiguity and fail closed.

## TPM Clear / device replacement
- [ ] Distinguish Startup from TPM2_Clear.
- [ ] Check whether key object belongs to SPS/EPS or PPS/platform hierarchy.
- [ ] Check TPMA_NV_PLATFORMCREATE for the witness NV Index.
- [ ] Do not assume a surviving platform-created NV witness means the owner-hierarchy HMAC key survived.
- [ ] On TPM replacement, establish a new EK/attestation identity; object Name and NV Name are not device identity.
- [ ] Use independent offline migration authorization when old key/witness continuity is unavailable.
