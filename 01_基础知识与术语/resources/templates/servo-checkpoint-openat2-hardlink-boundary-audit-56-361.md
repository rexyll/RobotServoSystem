# 56.361 hard-link provenance and openat2 audit checklist

- [ ] Original regular file is created outside the trusted directory on the same filesystem.
- [ ] Hard-link alias is created inside trusted directory.
- [ ] st_dev/st_ino match and st_nlink reflects both names.
- [ ] openat2 BENEATH|NO_XDEV|NO_MAGICLINKS opens the in-tree hard-link name.
- [ ] fstat of opened fd matches the outside file inode.
- [ ] Symlink escape control is rejected with EXDEV.
- [ ] Independent outside open conflicts with flock held through inside hardlink alias.
- [ ] Releasing inside lock allows outside alias to acquire LOCK_EX.
- [ ] Conclusions are scoped to the tested local filesystem; no NFS/SMB/FUSE generalization.
- [ ] No production single-link policy or creation policy is imposed.
