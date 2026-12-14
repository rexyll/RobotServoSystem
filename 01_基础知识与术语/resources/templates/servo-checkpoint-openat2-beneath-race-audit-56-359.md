# 56.359 openat2 BENEATH TOCTOU audit checklist

- [ ] Preflight uses an in-tree symlink and records resolved target before mutation.
- [ ] Symlink replacement occurs atomically after preflight but before open.
- [ ] Plain dirfd-relative open demonstrates the outside payload can be read.
- [ ] openat2 uses BENEATH and explicitly NO_MAGICLINKS in the same syscall as open.
- [ ] Same replaced escape path is rejected with EXDEV.
- [ ] Stress writer atomically alternates in-tree and out-of-tree symlink targets.
- [ ] Reader checks exact payload for every successful open.
- [ ] No outside payload is ever accepted from openat2.
- [ ] Only EXDEV, EAGAIN and benign ENOENT are counted as errors.
- [ ] Writer performs all expected replacement rounds and exits.
- [ ] EAGAIN occurrence is not made a deterministic pass requirement.
- [ ] No production checkpoint path code is modified.
