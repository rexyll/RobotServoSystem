# staging basename 替换竞态审计模板

- 日期：
- OS / 文件系统：
- Python 版本：
- commit：

## 目录 fd 与 staging inode
- [ ] 打开父目录 fd
- [ ] 打开 staging fd 并记录 fstat(st_dev, st_ino, st_nlink)
- [ ] 注入 staging basename 替换
- [ ] 记录仅 dirfd 发布是否发布替代 inode

## 目录项身份复核
- [ ] 比较已打开 fd 与目录项的 st_dev/st_ino
- [ ] 检查普通文件类型及 link count
- [ ] 身份不一致时拒绝发布
- [ ] 旧目标保持不变

## 限制
身份比较后到 rename 之间仍有 TOCTOU 窗口；本审计不能证明彻底消除竞态或生产服务已实现防护。
