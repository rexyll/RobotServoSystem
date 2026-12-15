# TCG TPM 2.0 HMAC-authenticated registry notes — 56.393

**Scope:** engineering notes derived from the published TPM 2.0 Library Version 185 (2026-03-12) and Python documentation. This file preserves official links and a short implementation summary; it does not reproduce specification text.

## TPM command constraints

- TCG TPM 2.0 Library Part 3, Version 185, §15.5 TPM2_HMAC: the handle is a keyed-hash object; its sign attribute must be set and restricted must be clear.
- Part 3, §17.2 TPM2_HMAC_Start: starts an HMAC sequence using a keyed-hash object with the corresponding usage attributes.
- Part 3, §17.7 TPM2_SequenceUpdate: updates an in-progress sequence; the specification guarantees support for at least 1024 octets per update command.
- Part 3, §17.8 TPM2_SequenceComplete: supplies final data and returns the HMAC result, completing/flushing the sequence handle.
- TCG Part 1, Version 185, §22.1.3 describes the keyed-hash sign attribute and HMAC/SMAC key use. Symmetric HMAC verification requires an entity possessing the HMAC secret; this is not a public-key signature.

## Key design

The production key identity should be derived from the TPM object's public Name, and the HMAC key itself should remain in a TPM-protected keyed-hash object. The object's authorization policy must restrict who can request HMAC operations. A TPM-resident key does not by itself protect against an authorized hostile process that can invoke the object.

For a small registry, an implementation may use TPM2_HMAC if the input fits the implementation's command buffer. For larger data, stream canonical bytes through TPM2_HMAC_Start / TPM2_SequenceUpdate / TPM2_SequenceComplete. A conservative portable update size is 1024 octets. If the TPM resets or the sequence handle is lost, restart the complete MAC calculation from the beginning.

## Python test model

Python's HMAC API permits incremental updates; updating with successive chunks is equivalent to hashing the concatenation. hmac.compare_digest should be used for tag comparison. The test's file-backed provider is deliberately outside the registry root and checks file owner/mode/link count/inode, but it is not resistant to disk-image rollback, privileged local access or memory disclosure.

## Registry threat model

- HMAC detects same-revision content changes by an actor who can write registry storage but cannot obtain or invoke the HMAC key.
- HMAC does not prevent replay of an older, correctly authenticated envelope.
- Bind the external TPM NV Index Name and raw counter value into the authenticated envelope; compare both with the actual TPM state.
- The TPM monotonic counter detects revision rollback; HMAC authenticates content. Neither replaces filesystem dirfd anchoring, inode checks, namespace guard flock or directory permissions.

## Official references

- TCG Part 3, Version 185: https://cdn.trustedcomputinggroup.org/production/Trusted_Platform_Module_2_0_Library_Part_3_Commands_Version_185_pub_87a5c10230.pdf
- TCG Part 1, Version 185: https://cdn.trustedcomputinggroup.org/production/Trusted_Platform_Module_2_0_Library_Part_1_Architecture_Version_185_pub_2a3392dc49.pdf
- Python hmac documentation: https://docs.python.org/3/library/hmac.html
- Python json documentation: https://docs.python.org/3/library/json.html

Access date: 2026-12-15.
