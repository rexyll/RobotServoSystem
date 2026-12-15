# Lock generation manifest interruption recovery checklist — 56.388

## Before rotation
- [ ] Acquire namespace guard LOCK_EX and ensure all workers released LOCK_SH.
- [ ] Create a unique immutable generation directory and sidecar lock.
- [ ] fsync sidecar, generation directory and root directory.
- [ ] Write and fsync a temporary active-generation manifest.

## Interruption before manifest rename
- [ ] Treat the old active manifest as authoritative.
- [ ] Keep the new generation directory and temp manifest as orphan evidence.
- [ ] Do not select the highest-numbered directory automatically.
- [ ] Re-verify old active directory and sidecar identities.

## Interruption after manifest rename
- [ ] Read the active manifest; do not roll back based only on a missing completion record.
- [ ] Verify the referenced directory and sidecar dev/inode.
- [ ] If identities match, fsync the root directory to retry the pending directory-entry sync.
- [ ] If any identity mismatches, fail closed; preserve old/new directories and manifest.
- [ ] Never fall back to a previous generation automatically.

## Evidence boundary
- [ ] Distinguish process SIGKILL from kernel crash and power loss.
- [ ] Treat synthetic EIO as control-flow injection only.
