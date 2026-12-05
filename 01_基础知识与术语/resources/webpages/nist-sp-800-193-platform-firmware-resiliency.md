# NIST SP 800-193 — Platform Firmware Resiliency Guidelines

- Publisher: NIST
- Published: 2018-05-04
- Official page: https://csrc.nist.gov/pubs/sp/800/193/final
- DOI: https://doi.org/10.6028/NIST.SP.800-193
- Accessed: 2026-12-05
- Source ID: SRC-01-0340

## Verified points

SP 800-193 provides technical guidance for platform firmware resiliency. Its core approach is to protect firmware and associated data against unauthorized changes, detect unauthorized changes that occur, and recover rapidly and securely. Firmware is a privileged foundation of platform startup and operation; compromise can render a system inoperable or require manufacturer intervention.

## Servo-system application

Apply the protect-detect-recover model to immutable boot stages, bootloader updates, firmware partitions, configuration data, recovery images, and update-state storage. Validate interrupted updates, corrupted images, unauthorized modifications, and restoration paths. Recovery must not silently bypass signature verification or anti-rollback policy.

This file is an original research summary, not a reproduction of the publication.