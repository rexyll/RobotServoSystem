# 发布路径链接边界审计模板

- 日期：
- OS / 文件系统：
- Python 版本：
- commit：

## 测试
- [ ] staging 符号链接被拒绝
- [ ] staging 硬链接被拒绝
- [ ] destination 符号链接被替换而非跟随
- [ ] 外部 referent 内容不变
- [ ] 普通单链接 staging 正常发布
- [ ] 旧目标在拒绝场景保持不变

## 证据
- staging lstat mode：
- staging st_nlink：
- 目标文件 SHA-256 前/后：
- referent SHA-256 前/后：
- 运行平台：

## 限制
确认本项为测试侧发布器验证；说明 lstat/replace 的 TOCTOU 限制，不得推断生产服务已具备该防护。
