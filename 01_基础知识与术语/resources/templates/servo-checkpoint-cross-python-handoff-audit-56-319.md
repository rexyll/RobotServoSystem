# 跨 Python 版本 checkpoint 文件交接审计模板

## 生产者
- CI run / commit：
- OS / runner / CPU：
- Python implementation / full version：
- checkpoint format / format_version：
- run-definition / source fingerprint：
- checkpoint SHA-256：

## 文件交接
- Artifact 名称：
- 消费者是否下载同一 artifact：
- 消费前 SHA-256：
- 消费后 SHA-256：
- 文件字节是否保持不变：

## 消费者
- OS / runner / CPU：
- Python implementation / full version：
- stored environment：
- current environment：
- 是否匹配：
- 生产 loader 结果：
- 精确拒绝错误：
- resume_count（仅成功路径）：

## 验收
- [ ] 相同环境实际恢复成功
- [ ] 不同 Python 版本由生产 loader fail closed
- [ ] 拒绝路径不修改 checkpoint 文件
- [ ] 聚合器覆盖全部消费者版本
- [ ] CI 全 workflow 成功

## 结论与限制
- 已验证的 Python 版本范围：
- 未验证的 Python 实现、CPU 架构和 OS：
- 是否执行完整续算：
- 是否修改生产 schema / fingerprint / lock / defaults：
- 禁止外推的兼容性结论：
