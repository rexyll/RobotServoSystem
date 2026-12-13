# Checkpoint 恢复证据链审计记录

- 运行/案例 ID：
- 检查时间（含时区）：
- checkpoint 绝对路径：
- 文件 SHA-256：
- 设备号 / inode / 文件大小：
- checkpoint 格式版本：
- run_definition_sha256：
- source_fingerprint_sha256：
- payload integrity_sha256：
- 状态 / resume_count：
- replicate attempt 数：
- evidence manifest 版本及存放位置：

## 恢复判定

- [ ] evidence 与当前文件字节摘要一致
- [ ] 文件对象身份一致（同一文件系统上下文内）
- [ ] checkpoint payload integrity 校验通过
- [ ] 运行定义指纹一致
- [ ] 源代码指纹一致
- [ ] Python 环境一致
- [ ] schedule 与 random seeds 满足恢复约束
- [ ] loader 恢复后的状态变化符合预期

## 异常分类

- [ ] 内容摘要不一致 / payload 损坏
- [ ] 内容相同但文件对象身份变化
- [ ] 运行定义不兼容
- [ ] 源代码或环境不兼容
- [ ] 其他： 

说明：manifest 未签名时不能提供不可抵赖性；inode 只在有限文件系统上下文中有意义。不要把本审计记录当作生产恢复协议或安全签名。
