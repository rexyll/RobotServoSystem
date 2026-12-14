# checkpoint publisher 所有权与消费者访问审计模板（56.334）

## 身份与部署
- 接收目录路径：
- 发布进程 UID/GID：
- staging 创建进程 UID/GID：
- 下游消费者 UID/GID：
- 是否存在 user namespace / idmapped mount：

## staging 与旧目标元数据
- staging device/inode：
- staging UID/GID/mode：
- 旧目标 UID/GID/mode：
- staging 是否位于接收目录内部：
- 接收目录 owner/group/mode/setgid/sticky：

## 发布后验证
- replace 是否成功：
- 发布目标是否与 staging inode 一致：
- 发布目标 UID/GID/mode：
- 是否继承旧目标元数据（预期否）：
- setgid 目录是否影响 moved-in staging group（预期否）：

## 消费者访问
- 消费者 UID/GID：
- 能否 traverse 父目录：
- 能否打开发布文件：
- PermissionError / ACL / MAC 结果：
- 是否需要受控 owner/group transition：

## 审计结论
- UID/GID 契约是否明确：
- 是否避免未经授权自动 chown/chmod：
- 普通用户测试与 root 条件测试结果：
- ACL / NFS/SMB / Windows ACL / container namespace 是否覆盖：
