# checkpoint publisher staging mode 竞态审计模板（56.332）

## 环境
- OS / kernel：
- Python：
- 文件系统 / mount：
- 发布进程 UID/GID：
- 是否存在其他同 UID 写入者：

## staging 初始状态
- basename：
- device / inode：
- type / nlink：
- 初始 mode：
- 期望 mode：
- 检查所用 fd 是否一直保留至 replace：

## 权限变更注入
- 注入时点（初检后 / fchmod后 / 最终复核后）：
- 注入主体和权限：
- 变更前后 mode：
- fd fstat mode：
- basename stat mode：

## 发布结果
- replace 是否成功：
- 发布目标 mode：
- 文件内容摘要：
- 是否发生身份替换：
- 旧目标/ staging 是否保持预期：

## 工程边界
- 是否明确最后检查到 rename 的竞态窗口：
- 目录写权限、UID隔离、私有 staging 目录是否配置：
- ACL / MAC / NFS/SMB / Windows ACL 是否覆盖：
- 是否只为测试侧模型，未变更生产实现：
