# O_TMPFILE 创建期元数据与 linkat 目标目录审计清单（56.367）

- [ ] 确认 O_TMPFILE 受目标文件系统支持；不支持时记录 skip 和文件系统信息。
- [ ] 明确 O_TMPFILE 创建目录；记录其文件系统、挂载选项、owner/group、mode 与 setgid 位。
- [ ] 明确进程 effective UID/GID 与 umask；不要在多线程生产进程中通过临时切换 umask 进行无锁检查。
- [ ] 检查创建目录是否有 POSIX default ACL；记录完整 ACL，而不只看传统 mode 位。
- [ ] 无 default ACL 时核对 requested mode 与 umask 的结果。
- [ ] 有 default ACL 时核对 access ACL 继承、mode 对继承权限的上限，以及 umask 被忽略的事实。
- [ ] 验证 setgid 父目录下新 inode 的 GID；不要跨文件系统/挂载选项推断。
- [ ] 在 linkat 前记录 inode dev/inode、UID/GID、mode、nlink 与 access ACL。
- [ ] linkat 后确认目标名称与源 fd 指向同一 inode，并重新读取 UID/GID、mode 与 access ACL。
- [ ] 明确目标目录 write/execute、sticky bit、hard-link policy 与跨文件系统限制仍会约束链接操作。
- [ ] 不得声称目标目录的 default ACL/setgid 会在 linkat 时重新应用。
- [ ] 不得把该实验写成生产 publisher 实现、crash-consistency 或掉电持久性证明。
