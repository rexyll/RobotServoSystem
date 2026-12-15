# TPM clear, persistent object and device identity notes — 56.395

**Scope:** engineering notes from TCG TPM 2.0 Library Version 185 (2026-03-12) and TPM key-attestation guidance. This file preserves links and summaries, not specification text.

## TPM2_Clear

TCG TPM 2.0 Library Part 1 describes TPM2_Clear as flushing objects associated with the Storage Primary Seed (SPS) and Endorsement Primary Seed (EPS) hierarchies; PPS / Platform hierarchy objects are not affected. It releases NV Index locations that do not have TPMA_NV_PLATFORMCREATE set, resets owner/endorsement/lockout authorization values and policies, and replaces the SPS. Therefore an owner-hierarchy persistent HMAC key and an owner-created NV counter must not be assumed to survive Clear; a platform-created NV index may remain while an owner key has still been lost.

## TPM2_Startup and persistent objects

Transient objects are TPM RAM objects and are flushed on startup. A persistent object is stored in TPM NV memory using TPM2_EvictControl and is not cleared merely by TPM2_Startup. Handle behavior and hierarchy authorization determine object lifecycle; Startup is not equivalent to TPM2_Clear.

## TPM identity

An EK is an asymmetric key associated with a TPM and can be used as a device identity anchor. A manufacturer EK certificate may not be present on every TPM. Deployments should use an authenticated EK certificate chain, attestation, or a controlled enterprise provisioning anchor rather than trusting a caller-supplied device label.

## Disaster recovery

A replacement TPM is a new trust domain even when its registry revision, key name string or counter value appears similar. Recovery should require an external one-time authorization binding the old snapshot digest and old TPM/NV identity to the new TPM identity, new NV anchor and new HMAC key Name. A local software fixture cannot prove the security of this migration authority.

## Official references

- TCG TPM 2.0 Library Part 1, Version 185: https://trustedcomputinggroup.org/wp-content/uploads/Trusted-Platform-Module-2.0-Library-Part-1-Architecture_Version-185_pub.pdf
- TCG TPM 2.0 Library Part 3, Version 185: https://cdn.trustedcomputinggroup.org/production/Trusted_Platform_Module_2_0_Library_Part_3_Commands_Version_185_pub_87a5c10230.pdf
- Microsoft TPM Key Attestation: https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/component-updates/tpm-key-attestation
- Microsoft TPM fundamentals: https://learn.microsoft.com/en-us/windows/security/hardware-protection/tpm/tpm-fundamentals

Access date: 2026-12-15.
