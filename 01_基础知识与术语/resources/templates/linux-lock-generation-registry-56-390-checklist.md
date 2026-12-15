# Immutable lock-generation durable registry checklist — 56.390

## Registry
- [ ] One versioned registry stores revision, namespace guard identity, active generation and retained/active generation identities.
- [ ] Validate exact schema, monotonic IDs, one newest active record and SHA-256 digest.
- [ ] Treat SHA-256 as unkeyed corruption detection, not authentication.
- [ ] Open registry and guard relative to a trusted root dirfd with O_NOFOLLOW; verify guard dev/inode.

## Rotation
- [ ] Acquire namespace guard LOCK_EX and re-read current registry.
- [ ] Reject stale revision; next revision must be exactly old+1.
- [ ] Create generation, fsync sidecar, generation directory and root directory.
- [ ] Write unique O_EXCL/O_NOFOLLOW temporary registry and fsync its fd.
- [ ] Atomically replace registry name, then fsync root directory.

## Recovery and GC
- [ ] Before replace: old snapshot remains authoritative; new generation/temp are unregistered orphans.
- [ ] Never auto-adopt/delete unregistered directories by scanning names alone.
- [ ] After replace but before root fsync: verify registry, guard and active identity; retry root fsync, do not roll back.
- [ ] GC takes the same namespace guard LOCK_EX.
- [ ] GC only enumerates registry entries marked retained and revalidates directory/sidecar identities.
- [ ] Any invalid schema, digest, revision, guard or active identity fails closed.