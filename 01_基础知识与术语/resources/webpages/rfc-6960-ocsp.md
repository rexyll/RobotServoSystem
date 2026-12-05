# RFC 6960 — Online Certificate Status Protocol (OCSP)

- Publisher: IETF / RFC Editor
- Published: 2013-06
- Official page: https://www.rfc-editor.org/info/rfc6960/
- Accessed: 2026-12-05
- Source ID: SRC-01-0349

## Verified points

RFC 6960 specifies a protocol for querying certificate status without requiring the client to retrieve a complete CRL. A response can report good, revoked, or unknown and carries freshness-related fields such as thisUpdate and nextUpdate. The RFC Editor page lists updates RFC 8954 and RFC 9654.

## Servo-system application

Define OCSP responder trust, response-signature validation, freshness checks, cache lifetime, offline behavior, and handling of unknown or unavailable status. A good response is not a substitute for certificate path validation or identity/usage checks. Industrial sites that are offline or intermittently connected need controlled status-data distribution and expiry policies.

This is an original technical summary.