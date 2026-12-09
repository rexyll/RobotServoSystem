# Robot OT evidence authenticity — specification source notes

Access date: 2026-12-09. Sources are recorded for the 56.181 design and its trust-boundary decisions. Repository implementation uses Ed25519, DSSE and in-toto Statement v1; it is not an RFC 3161 TSA client, Sigstore client, PKI certificate validator or WORM provider integration.

## Reused sources

- SRC-01-0968 — DSSE Protocol and JSON Envelope v1.0.2: DSSE pre-authentication encoding binds the UTF-8 payload type and exact payload bytes. The envelope keyid is an unauthenticated hint and must not be used as the trust decision. Trust comes from an independently provisioned public-key policy.
- SRC-01-0969 — in-toto Attestation Framework v1.2: separates Predicate, Statement, Envelope and Bundle. The current detached DSSE envelope carries an in-toto Statement v1; the 56.180 folder bundle is not represented as an in-toto Bundle.

## SRC-01-0970 — OpenSSL pkeyutl, OpenSSL 3.5

- URL: https://docs.openssl.org/3.5/man1/openssl-pkeyutl/
- Access date: 2026-12-09.
- Used for Ed25519 key generation/public-key extraction, raw one-shot signing and verification. The code requires OpenSSL 3.x and writes key material with restrictive permissions.
- Boundary: local OpenSSL PEM key use is not HSM/PKCS#11 protection, managed key custody, identity proof or FIPS validation by itself.
- Verification level: E1 — OpenSSL official documentation.

## SRC-01-0971 — RFC 3161 Time-Stamp Protocol

- URL: https://www.rfc-editor.org/info/rfc3161/
- Publication: 2001; subsequently updated by RFC 5816.
- Access date: 2026-12-09.
- Used to distinguish a signed self-asserted issuedAt value from a TSA token that binds a message imprint to a TSA time assertion. A TSA token proves existence of the imprint by the asserted time under the TSA trust model; it does not independently establish the requester's legal identity or truth of the evidence.
- Verification level: E1 — IETF Standards Track RFC.

## SRC-01-0972 — NIST SP 800-53 Rev. 5.1

- URL: https://csrc.nist.gov/CSRC/media/Projects/risk-management/800-53%20Downloads/800-53r5/SP_800-53_v5_1-derived-OSCAL.pdf
- Access date: 2026-12-09.
- Used for audit-information protection (AU-9), non-repudiation/identity/chain-of-custody considerations (AU-10), and retention (AU-11).
- Version note: do not cite AU-10(5) Digital Signatures as an active v5.1 control enhancement; it was withdrawn and incorporated into SI-7. Organizational baselines and control tailoring remain necessary.
- Verification level: E1 — NIST official control catalog.

## SRC-01-0973 — Sigstore documentation and Bundle

- URLs: https://docs.sigstore.dev/ ; https://docs.sigstore.dev/about/bundle/
- Bundle specification referenced: v0.3.2 (2025-01-14).
- Access date: 2026-12-09.
- Used to map a future managed identity-bound signing option: short-lived Fulcio certificates, OIDC identity claims, Rekor transparency log and verifiable inclusion/timestamp material. This repository's OpenSSL/DSSE signing is not Sigstore and does not verify Rekor.
- Verification level: E1 — Sigstore official documentation/specification.

## SRC-01-0974 — Amazon S3 Object Lock

- URLs: https://docs.aws.amazon.com/us_en/AmazonS3/latest/userguide/object-lock.html ; https://docs.aws.amazon.com/us_en/AmazonS3/latest/userguide/object-lock-managing.html
- Access date: 2026-12-09.
- Used to distinguish Governance mode from Compliance mode. Governance-mode retention can be bypassed by a principal with the relevant bypass permission; Compliance mode prevents deletion/overwrite for the protected retention period under its documented model. Verify bucket/account policy, versioning, retention defaults, legal hold, audit logs and privileged bypass permissions.
- Verification level: E1 — AWS official documentation.

## SRC-01-0975 — Azure immutable Blob Storage

- URL: https://learn.microsoft.com/en-us/azure/storage/blobs/immutable-storage-overview
- Access date: 2026-12-09.
- Used for time-based retention and legal-hold WORM design options. Verify account/container configuration, locked policy status, role assignments, versions, legal-hold tags, retention period and audited readback.
- Verification level: E1 — Microsoft official documentation.

## Implementation and deployment boundary

- Trust policy, its exact SHA-256 anchor and trusted public keys must be distributed independently of the evidence package.
- The current verifier accepts only ACTIVE Ed25519 keys, checks DER SubjectPublicKeyInfo SHA-256 fingerprints, signer identity uniqueness, signature threshold, required roles and allowed purpose.
- Key IDs in the DSSE envelope are lookup hints; they are not independently trusted.
- The predicate timestamp is self-asserted signer clock time. No RFC 3161 token, Sigstore certificate/Rekor proof, HSM, PKCS#11, external revocation service, WORM provider API, or legal-identity identity-proof system is implemented.
