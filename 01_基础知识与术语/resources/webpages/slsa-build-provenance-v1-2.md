# SLSA v1.2 — Build Provenance

- 官方规范：https://slsa.dev/spec/v1.2/build-provenance
- Predicate type：`https://slsa.dev/provenance/v1`
- 版本：1.2；状态：Approved；访问日期：2026-12-05
- 来源编号：SRC-01-0406

## 核心内容
Build Provenance 是绑定到软件制品的可验证构建元数据，说明制品由哪个 builder、通过何种构建定义、使用哪些输入/依赖产生。关键结构包括 subject、predicateType、buildDefinition、externalParameters、resolvedDependencies、runDetails 和 builder。输出制品通过密码学摘要标识；builder 身份代表必须信任的构建平台边界。

## 对机器人伺服系统的映射
- 为每个固件、控制器镜像、驱动器参数工具和工程软件发布包记录制品 SHA-256、源提交、构建类型、工具链、依赖和构建平台。
- 对外部构建参数进行消费端校验，避免仅相信构建任务提交者自述。
- 将构建 ID、日志摘要、工具链版本、依赖锁定信息和发布记录关联。
- 将 provenance 与 SBOM、VEX、许可证合规记录和发布签名绑定。

## 适用边界
Provenance 证明的是构建过程声明及其信任边界，不自动证明源代码正确、编译器无恶意、测试充分或制品无漏洞；消费者必须校验签名、builder 身份、输入和策略。