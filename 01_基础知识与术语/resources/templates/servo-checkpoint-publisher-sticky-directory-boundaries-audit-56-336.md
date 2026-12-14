# Checkpoint publisher sticky directory audit template — 56.336

## Environment
- OS / kernel:
- Filesystem and mount:
- Python version:
- Test execution identity:
- Root account / capability context:
- `nobody` UID:GID:
- `daemon` UID:GID:

## Receiver directory
- Receiver path:
- Owner UID:GID:
- Mode (octal):
- Sticky bit present:
- Directory write/execute permissions:
- Is the publisher the directory owner:

## Source staging and existing target
- Staging owner UID:GID:
- Staging mode:
- Target owner UID:GID:
- Target mode:
- Does target exist before replace:
- Publisher owns staging:
- Publisher owns target:

## Test outcome

| Scenario | Expected | Observed | Source unchanged on denial | Target unchanged on denial | Pass/Fail |
|---|---|---|---|---|---|
| Publisher owns staging only; target owned by another user | EPERM | | | | |
| Publisher owns staging and existing target | Replace allowed | | N/A | N/A | |
| Publisher owns receiver directory; files owned by another user | Replace allowed | | N/A | N/A | |

## Interpretation
- Sticky-bit rule verified:
- Directory-owner exception verified:
- File-owner exception verified:
- Privileged `CAP_FOWNER` path excluded by dropping child UID/GID:
- Any platform/filesystem-specific difference:

## Scope and release gate
- This audit is an OS-semantics observation, not proof of production publisher enforcement.
- Do not infer policy for NFS/SMB, containers, idmapped mounts, Windows ACL, or MAC frameworks.
- Do not change production owner/group policy or checkpoint protocol without an explicit design decision.
