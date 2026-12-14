# 56.365 protected_regular / protected_fifos audit checklist

- [ ] Root harness reads both sysctls and confirms values are within 0/1/2.
- [ ] No sysctl is written or changed.
- [ ] Existing nobody and daemon accounts are used; no account changes.
- [ ] Target owner differs from both caller and directory owner for deny cases.
- [ ] File owner equals caller case is allowed.
- [ ] File owner equals directory owner case is allowed.
- [ ] O_CREAT on foreign-owned regular file in 01777 follows protected_regular value.
- [ ] O_CREAT on foreign-owned FIFO in 01777 follows protected_fifos value.
- [ ] Existing path without O_CREAT opens successfully if ordinary mode permissions allow.
- [ ] Existing O_CREAT|O_EXCL path returns EEXIST.
- [ ] New O_CREAT|O_EXCL regular path is created and owned by caller.
- [ ] Group-writable sticky 01770 is protected only at sysctl value 2.
- [ ] Nonsticky 0777 and sticky non-writable 01755 controls are allowed.
- [ ] FIFO parent reader descriptor prevents unrelated ENXIO.
- [ ] All file operations use inherited dirfd + relative basename.
- [ ] No production lock creation protocol or directory permissions are changed.
