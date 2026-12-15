# Cross-directory RENAME_NOREPLACE recovery checklist — 56.377

## Capability and preconditions
- [ ] Confirm Linux renameat2 and RENAME_NOREPLACE support on the target filesystem.
- [ ] Do not silently fall back to ordinary rename when the flag is unsupported.
- [ ] Ensure staging and final are on the same mounted filesystem; handle EXDEV separately.
- [ ] Write and fsync payload; linkat a unique stage name; fsync staging parent if durable-stage recovery is required.

## Collision handling
- [ ] Call renameat2 with RENAME_NOREPLACE directly; do not use stat-then-rename.
- [ ] On EEXIST, leave final untouched and preserve the losing stage.
- [ ] Resolve generation policy before retrying to a distinct final name or cleaning the candidate.
- [ ] In concurrent races, require exactly one winner per final name; all losers must retain their own candidate identity.

## Completion
- [ ] After success, fsync destination and source directories as required by cross-directory policy.
- [ ] Verify final inode and digest correspond to the winning transaction.
- [ ] Do not assume remote NFS RPC failure proves rename did not happen; reconcile using transaction identity and final state.
