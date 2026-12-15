# Immutable lock-generation garbage-collection checklist — 56.389

## Trust anchors and locking
- [ ] Obtain root dirfd, namespace guard dev/inode, and quarantine dir dev/inode from trusted bootstrap.
- [ ] Acquire namespace guard LOCK_EX; all workers must hold LOCK_SH across the whole critical section.
- [ ] Re-read active manifest under the guard.
- [ ] Verify active generation directory and sidecar identity before considering any candidate.

## Candidate eligibility
- [ ] Candidate generation is strictly older than active generation.
- [ ] Candidate identity comes from a trusted generation inventory/rotation journal, not a name scan alone.
- [ ] Open candidate relative to root dirfd with O_DIRECTORY|O_NOFOLLOW and verify dev/inode.
- [ ] Open sidecar with O_NOFOLLOW; verify regular-file/dev/inode and acquire LOCK_EX|LOCK_NB.
- [ ] Preserve active generations, newer orphan generations, identity mismatches and busy sidecars.

## Quarantine then delete
- [ ] Open quarantine directory via root dirfd with O_DIRECTORY|O_NOFOLLOW and verify its pinned dev/inode.
- [ ] Move candidate with renameat2(RENAME_NOREPLACE); do not overwrite an existing quarantine item.
- [ ] fsync both source root directory and quarantine directory.
- [ ] Re-open quarantine item and verify its identity and exact allowed contents.
- [ ] Delete only the expected sidecar file and then rmdir the generation directory.
- [ ] If extra entries, symlinks or unknown objects exist, preserve the whole quarantine item; never recursively follow them.
- [ ] fsync quarantine directory after removal.

## Recovery and evidence
- [ ] On restart, reacquire LOCK_EX and revalidate active manifest, quarantine anchor and trusted generation record.
- [ ] Resume only a matching quarantine inode and expected contents.
- [ ] Return ALREADY_CLEANED only when both quarantine item and original generation path are absent.
- [ ] Treat synthetic intermediate-state tests as process-level recovery logic, not kernel-crash or power-loss proof.
