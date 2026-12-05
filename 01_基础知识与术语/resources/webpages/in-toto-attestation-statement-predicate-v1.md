# in-toto Attestation — Statement and Predicate v1

- Statement：https://github.com/in-toto/attestation/blob/main/spec/v1/statement.md
- Predicate：https://github.com/in-toto/attestation/blob/main/spec/v1/predicate.md
- Framework：https://github.com/in-toto/attestation
- 访问日期：2026-12-05；来源编号：SRC-01-0408

## 核心内容
in-toto Attestation 将证明结构分为 Envelope、Statement 和 Predicate 等层次。Statement 将证明绑定到 subject，subject 应使用摘要标识不可变的软件制品；predicateType 标识声明语义，predicate 承载类型化元数据。Envelope 负责认证/序列化层面的封装。常见 predicate 包括 SLSA Provenance、SBOM 和测试结果等。

## 对机器人伺服系统的映射
- 将固件镜像、控制器应用、升级包和工程工具作为 subject，并绑定制品摘要。
- 将构建证明、测试结果、SBOM、扫描结果和发布验证结果作为不同 predicate 类型。
- 消费端先验证封装和签名，再校验 subject 摘要，最后按 predicateType 解析和执行策略。
- 自定义 predicate 应使用稳定且有文档的类型 URI。

## 适用边界
Attestation 是结构化声明和证据封装机制；其可信度取决于签名者、证明生成位置、subject 匹配和消费端策略，不能仅凭 JSON 格式正确就认定声明真实。