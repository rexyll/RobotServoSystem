# 56.364 FSUID/EUID protected_symlinks audit checklist

- [ ] Root harness and protected_symlinks=1 are confirmed; sysctl is not modified.
- [ ] Sticky parent directory is mode 01777 and root-owned.
- [ ] Symlink owner is nobody and parent directory owner differs.
- [ ] Existing nobody and daemon accounts are used without system changes.
- [ ] Both children use identical RUID=nobody, EUID=daemon, saved UID=nobody.
- [ ] First child sets FSUID=nobody and successfully follows the symlink.
- [ ] Second child sets FSUID=daemon while EUID remains daemon and receives EACCES.
- [ ] Kernel-reported /proc/self/status Uid tuple verifies FSUID and EUID separately.
- [ ] Both opens use the same inherited directory fd and same basename.
- [ ] No setfsuid recommendation is made for new production programs.
- [ ] No production permission policy or checkpoint code is changed.
