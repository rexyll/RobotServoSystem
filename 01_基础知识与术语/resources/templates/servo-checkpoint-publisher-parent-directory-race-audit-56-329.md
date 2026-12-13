# 父目录替换竞态与 dirfd 锚定审计模板

- 日期：
- OS / 文件系统：
- Python 版本：
- commit：

## 路径字符串发布
- [ ] staging 校验发生在竞态注入前
- [ ] 父目录在校验后被重命名
- [ ] 原路径由新目录占位
- [ ] 记录发布是否被重定向
- 实际 target 内容 SHA-256：

## dirfd 锚定发布
- [ ] 打开目录时使用 O_DIRECTORY / O_NOFOLLOW（平台支持时）
- [ ] staging 使用 dir_fd 相对打开并 fstat
- [ ] 发布使用 src_dir_fd / dst_dir_fd
- [ ] 父目录替换后仍发布到原目录对象
- 实际 target 内容 SHA-256：

## 限制
明确这是测试侧模型；记录平台是否支持 dir_fd 相对操作；不得推断生产实现已经采用此方案。
