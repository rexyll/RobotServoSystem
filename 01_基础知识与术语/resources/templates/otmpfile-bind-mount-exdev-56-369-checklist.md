# O_TMPFILE same-device/different-mount linkat 审计清单（56.369）

- [ ] 在独立 mount namespace 中执行 bind mount；禁止在宿主机共享 mount namespace 直接操作。
- [ ] 在 namespace 内将 mount propagation 设置为 MS_PRIVATE | MS_REC。
- [ ] 记录 source 与 bind-target 两个目录 fd 的 st_dev。
- [ ] 记录两个目录 fd 的 /proc/self/fdinfo mnt_id。
- [ ] 验证 st_dev 相同、mnt_id 不同后，才执行语义断言。
- [ ] 在 source mount 创建 O_TMPFILE，确认 st_nlink=0。
- [ ] linkat 到 bind-mounted target 应返回 EXDEV。
- [ ] 失败后核验源 fd 的 dev/inode、st_nlink 和 payload 未变。
- [ ] 核验两个目录路径均未出现发布目录项。
- [ ] 在子进程退出前执行 umount2(MNT_DETACH) 和清理。
- [ ] 若 namespace/bind mount 权限不足，只能记录 skip，不得记为通过。
