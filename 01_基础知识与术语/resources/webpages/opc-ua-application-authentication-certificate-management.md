# OPC UA — Application Authentication and Certificate Management

- Publisher: OPC Foundation
- Part 2 Security Model: https://reference.opcfoundation.org/specs/OPC-10000-2/4.10
- Part 12 Certificate Management: https://reference.opcfoundation.org/specs/OPC-10000-12/7
- Accessed: 2026-12-05
- Part 12 page version: v1.05.07
- Source ID: SRC-01-0350

## Verified points

OPC UA Application Authentication assigns an ApplicationInstanceCertificate to each application instance and exchanges it during SecureChannel establishment. The receiver checks trust using administrator-managed TrustLists, which can contain CAs and CRLs. Part 12 defines CertificateManager, CertificateGroup, TrustList, Push/Pull management, and certificate/trust-list update workflows. The workflow includes updating trust information before changing certificates where required.

## Servo-system application

Use OPC UA application identity for controller, engineering tool, and device-management interactions where supported. Do not confuse HTTPS transport with OPC UA application authentication, or SecureChannel establishment with authorization to invoke motion-affecting methods. Verify actual profiles, certificate types, trust-list policy, and implementation version.

This summary is not a substitute for the normative OPC UA specifications.