# O_TMPFILE / linkat 跨文件系统边界审计清单（56.368）

- [ ] 记录 O_TMPFILE 创建目录的绝对路径、文件系统类型、mount ID、st_dev 和挂载选项。
- [ ] 记录最终发布目标目录的 mount ID、st_dev 与文件系统类型。
- [ ] 不以 st_dev 相同作为“必然属于同一 mounted filesystem”的唯一依据。
- [ ] linkat 返回 EXDEV 时，确认 oldpath 与 newpath 是否跨 mount；不要对相同路径参数无限重试。
- [ ] EXDEV 后检查源 fd 仍有效、inode dev/inode 未改变、st_nlink 仍为 0、payload 可读取。
- [ ] 明确保留 fd 以便同 mount 重试，还是关闭最后 fd 放弃匿名 inode。
- [ ] 仅在同一 mounted filesystem 内重试 linkat；跨文件系统交付应采用复制到目标文件系统 staging inode 的独立方案。
- [ ] 目标目录检查需独立覆盖 write/execute、sticky bit、ACL、LSM、只读挂载和 hard-link policy。
- [ ] 对 NFS 等远程文件系统错误，按其语义检查目标目录项是否可能已创建，不要仅凭 syscall 返回值推断。
- [ ] 本地测试未覆盖 bind mount、网络文件系统、崩溃注入或掉电持久性，不得扩展结论。
