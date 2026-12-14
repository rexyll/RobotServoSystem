# checkpoint publisher 权限边界审计模板（56.331）

## 环境
- OS / kernel：
- Python：
- 文件系统 / mount：
- 执行身份（UID/GID，root or unprivileged）：
- 是否使用 ACL / MAC policy：

## staging 创建策略
- 创建 API：
- 请求 mode：
- 进程 umask（八进制）：
- 实际 staging mode：
- 是否在 finally 恢复 umask：
- 是否在多线程进程中修改全局 umask：

## 原子替换
- 旧目标 mode：
- staging mode：
- 替换前是否做 mode 检查：
- 替换后目标 mode：
- 内容摘要/长度：
- 观察到的 mode 是否来自 staging inode：

## 父目录访问
- 父目录 mode：
- write / execute / read 权限：
- replace 结果：
- 旧目标与 staging 是否保持：
- root 身份是否导致权限测试 skip：

## 结论与边界
- 是否仅为测试侧模型：
- ACL、xattr、所有权、NFS/SMB、Windows ACL 是否覆盖：
- 是否涉及生产代码变更（默认应为否）：
- 未验证事项与后续风险：
