# TPM 2.0 key Name and HMAC key rotation notes — 56.394

**Scope:** short implementation notes based on TCG TPM 2.0 Library Version 185 (2026-03-12); no specification text is reproduced.

## TPM object Name and NV Index Name

- Part 1 defines a TPM object Name from the object's nameAlg and a hash over the relevant handle/public area; NV Index Name is derived from the NV public area.
- Part 3 TPM2_Load loads the public/private object pair and returns the Name computed by the TPM. Applications should bind key IDs to the Name returned by the TPM, not to a filename or a caller-supplied alias.
- The Name is tied to the object's public area. For keyed-hash objects, changing the underlying HMAC key by creating a new object changes the relevant public-area unique material and results in a new Name.

## TPM2_ObjectChangeAuth is not HMAC key rotation

TPM2_ObjectChangeAuth changes the object's authorization value and returns a changed private area. The new authorization takes effect only after the returned private area is loaded. It does not replace the keyed-hash secret used as the HMAC key. Actual key rotation provisions a new keyed-hash object, loads it, and records its new TPM-computed Name.

## Recommended rotation lifecycle

1. Provision K2 as a new keyed-hash object and retain K1.
2. Register K2 as pending; continue to authenticate current registry with K1.
3. Prepare and persist the next registry envelope authenticated by K2, bound to expected NV counter C+1.
4. Increment and read back the same TPM NV Index; require exact C+1.
5. Atomically replace active registry and fsync its parent directory.
6. Reconcile active key from the authenticated registry envelope. Keep K1 verify-only until retention requirements expire.
7. Revoke K1 only after all required archived snapshots, backups and offline replicas have been migrated or expired.

## Crash windows

- Before witness increment: K1 remains active; prepared K2 is uncommitted.
- After witness increment but before registry replace: only a matching K2 prepared envelope may complete the transaction; missing K2 or invalid prepared data is fail-closed.
- After registry replace but before ancillary keyring bookkeeping: inspect the authenticated active envelope and reconcile K2 active / K1 verify-only. Avoid maintaining an independent active-key pointer as a second authority.

## Official references

- TCG TPM 2.0 Library Part 1, Version 185: https://cdn.trustedcomputinggroup.org/production/Trusted_Platform_Module_2_0_Library_Part_1_Architecture_Version_185_pub_2a3392dc49.pdf
- TCG TPM 2.0 Library Part 3, Version 185: https://cdn.trustedcomputinggroup.org/production/Trusted_Platform_Module_2_0_Library_Part_3_Commands_Version_185_pub_87a5c10230.pdf

Access date: 2026-12-15.
