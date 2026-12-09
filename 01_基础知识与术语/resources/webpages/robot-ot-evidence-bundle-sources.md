# Robot OT evidence bundle — specification source notes

Accessed: 2026-12-09. These sources inform the future authenticated-attestation direction. The 56.180 implementation itself deliberately creates an unsigned SHA-256 inventory and does not claim conformance to DSSE or in-toto.

## SRC-01-0968 — DSSE Protocol and JSON Envelope, version 1.0.2

- Protocol: https://github.com/dsse-lf/dsse/blob/master/protocol.md
- Envelope: https://github.com/dsse-lf/dsse/blob/master/envelope.md
- Document date/version: 2024-05-10, version 1.0.2.
- Relevant points: DSSE signs the pre-authentication encoding of the UTF-8 payload type and the exact serialized body. The payload type and body are authenticated; keyid is explicitly not authenticated. Verification must check that the payload type is supported and validate the signature using an independently trusted public key and policy.
- Application boundary: this repository does not create or verify signatures, does not manage private/public keys, and does not regard manifest.sha256 as a trust anchor. Future signing must define key custody, trust roots, key rotation/revocation and signer authorization separately.
- Verification level: E1 — upstream project specification.

## SRC-01-0969 — in-toto Attestation Framework Specification, v1.2

- Specification overview: https://github.com/in-toto/attestation/blob/main/spec/README.md
- v1 specification index: https://github.com/in-toto/attestation/blob/main/spec/v1/README.md
- Bundle layer: https://github.com/in-toto/attestation/blob/main/spec/v1/bundle.md
- Release: https://github.com/in-toto/attestation/releases/tag/v1.2.0
- Relevant points: the framework separates Predicate, Statement, Envelope and Bundle layers. A Bundle groups multiple attestations; the Bundle itself is not authenticated as a whole, while individual attestations are authenticated through envelope signature formats such as DSSE. The specification warns about deletion, replay and injection of attestations into a bundle.
- Application boundary: the 56.180 folder-based package is a project-specific file inventory, not an in-toto Bundle and not an attestation. The source is used to explain why grouping files alone does not establish authenticated provenance or prevent omission/replay.
- Verification level: E1 — upstream project specification.

## Use in 56.180

- SHA-256 is used only to compare exact byte streams against the generated manifest.
- manifest.sha256 detects accidental or uncoordinated changes only when the sidecar is itself trusted. Because it is stored beside the manifest, an actor who can replace both can recompute both.
- No signature is generated. The UNSIGNED status is explicit and checked by the verifier.
- The transfer log is a human-maintained record; its names, timestamps and storage references are assertions, not authenticated identity or trusted timestamp evidence.
