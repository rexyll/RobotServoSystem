# 跨 CPU 架构与 OS checkpoint 文件交接审计模板

## 生产者
- CI run / commit：
- OS / release / CPU：
- Python implementation / full version：
- checkpoint format：
- environment fingerprint：
- checkpoint SHA-256：

## Artifact
- artifact name：
- 是否为唯一生产文件：
- 消费者是否下载同一 artifact：
- producer SHA-256：

## 每个消费者
- OS / release / CPU：
- Python implementation / full version：
- stored environment：
- current environment：
- loader outcome：
- resumed：
- resume_count：
- SHA-256 before / after：
- 文件字节是否保持不变：

## 验收
- [ ] Linux x86_64
- [ ] Linux ARM64
- [ ] macOS Intel
- [ ] macOS Apple Silicon
- [ ] 四个平台 CPython 完整版本和 random state version 一致
- [ ] 全部调用生产 loader
- [ ] artifact SHA-256 跨平台一致
- [ ] 聚合器断言通过
- [ ] CI 全 workflow 成功

## 结论边界
- 是否只证明 loader 接受：
- 是否执行恢复后增量计算：
- 是否验证 RNG 后续序列：
- 是否验证浮点结果等价：
- 是否包含 Windows：
- 是否修改生产 schema / fingerprint / lock：
