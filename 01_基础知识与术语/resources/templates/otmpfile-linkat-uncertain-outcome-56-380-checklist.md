# linkat uncertain-outcome reconciliation checklist — 56.380

## After a questionable result
- [ ] Preserve the stage; do not unlink it based only on linkat errno.
- [ ] Acquire the transaction publisher/recovery lock.
- [ ] Verify stage type, dev/inode, size, SHA-256 and generation.
- [ ] Inspect final using fixed final dirfd + O_NOFOLLOW; fstat the opened object.

## Classification
- [ ] Final same dev/inode and matching payload/hash: classify as applied/ack uncertain; do not create another link.
- [ ] Final missing: classify as not observed; under the lock recheck and retry linkat.
- [ ] Retry returns EEXIST: inspect final again; same inode means prior success, different inode means collision.
- [ ] Final different inode, type or digest: preserve both and fail closed.

## Completion
- [ ] fsync final parent after verified creation.
- [ ] Only then unlink stage and fsync staging parent.
- [ ] Record transaction UUID, errno, observed identities, hashes and retry outcome.
- [ ] Do not describe a synthetic lost-ack test as an actual NFS server crash or network fault test.
