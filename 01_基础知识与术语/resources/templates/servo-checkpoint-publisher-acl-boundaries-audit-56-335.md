# checkpoint publisher POSIX ACL 审计模板（56.335）

## 环境
- OS / kernel：
- 文件系统 / mount：
- acl 包版本：
- setfacl/getfacl 版本：
- staging 创建 UID/GID：
- 发布进程 UID/GID：
- 下游消费者 UID/GID：

## 目录 ACL
- source access ACL：
- receiver access ACL：
- receiver default ACL：
- default ACL 是否存在命名用户/组：
- 是否有 mask：

## staging inode
- 创建位置（source / receiver）：
- 请求 mode：
- 创建后 access ACL：
- ACL mask：
- UID/GID/device/inode：
- 是否在接收目录内创建：

## 原子发布结果
- os.replace 是否成功：
- 发布目标 inode 是否等于 staging inode：
- 发布目标 access ACL：
- 旧目标 ACL 是否被保留（预期否）：
- receiver default ACL 是否自动合并（外部 staging 预期否）：
- mode / ACL mask 是否匹配：

## 变更检查
- chmod 前后 mode：
- chmod 前后 ACL mask：
- 命名 ACL 的有效权限是否变化：
- 目标消费者能否访问：

## 边界
- ACL xattr 是否可用：
- NFS/SMB、Windows DACL、idmapped mount、容器 namespace、MAC 是否覆盖：
- 是否只为测试侧模型，未变更生产策略：
