# Sigstore Cosign — Signing and Verification

- Quickstart：https://docs.sigstore.dev/quickstart/quickstart-cosign/
- Verification：https://docs.sigstore.dev/cosign/verifying/verify/
- Signing overview：https://docs.sigstore.dev/cosign/signing/overview/
- 访问日期：2026-12-05；来源编号：SRC-01-0409

## 核心内容
Cosign 用于对软件制品、blob 和容器镜像签名与验证。Sigstore keyless 工作流可通过 OIDC 身份认证获得短期证书，签名事件写入 Rekor 透明日志；验证方需持有制品、签名 bundle，并明确期望的证书身份和 OIDC issuer。也支持使用自有密钥或 KMS 的签名方式。

## 对机器人伺服系统的映射
- 对固件、控制器镜像、Bootloader、工程软件安装包和升级包签名。
- 发布流水线将签名权限限制在受控发布身份。
- 设备升级工具或维护站在安装前校验制品摘要、签名、证书身份、issuer 和信任策略。
- 保存签名 bundle、透明日志证据和验证报告，支持离线归档验证。

## 适用边界
签名证明某身份对特定摘要制品作出签署，不证明代码安全或签署者有权批准产品发布；必须校验身份约束、证书链、issuer、时间戳、透明日志和产品版本策略。