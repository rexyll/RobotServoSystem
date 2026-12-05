# NIST FIPS 186-5 — Digital Signature Standard

- Publisher: NIST
- Published: 2023-02-03
- Official page: https://csrc.nist.gov/pubs/fips/186-5/final
- Accessed: 2026-12-05
- Source ID: SRC-01-0341

## Verified points

FIPS 186-5 specifies algorithms for generating digital signatures. NIST describes digital signatures as mechanisms for detecting unauthorized data modification and authenticating the signatory. The publication page carries a planning note dated 2025-05-12 indicating issues to be corrected in a future update/revision and links potential errata; implementations must check the current errata.

## Servo-system application

Use signatures to authenticate firmware and release manifests. Keep signing private keys in controlled signing infrastructure, and place only the required verification trust anchors in the device. A signature does not encrypt firmware and does not by itself establish that the signing key's owner is trusted; key custody and certificate/trust-anchor policy remain essential.

This file is an original research summary, not a reproduction of the standard.