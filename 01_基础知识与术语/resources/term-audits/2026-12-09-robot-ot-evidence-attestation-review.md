# 术语与信任边界审查：56.181 DSSE 签名认证与不可变存储

日期：2026-12-09

## 术语分层

| 术语 | 56.181 工作定义 | 不代表 |
|---|---|---|
| 文件完整性 | 文件字节与56.180 manifest记录的SHA-256一致 | 来源身份、真实性或正确性 |
| 数字签名 | 使用私钥对DSSE PAE消息生成可由公钥验证的签名 | 签名者法律身份已被证明 |
| DSSE Envelope | 携带payloadType、payload、一个或多个签名的信封 | 信任根或独立身份目录 |
| in-toto Statement | 以subject digest绑定56.180 manifest的声明 | 事实内容已由第三方审计 |
| keyid | 由受信公钥DER编码摘要形成的检索标识 | DSSE中被签名或可单独信任的身份 |
| 外部信任策略 | 由接收端独立信任通道提供并固定SHA-256的公钥、角色、状态和阈值规则 | 只放在证据包里的可自我证明文件 |
| 可信时间戳 | 由受信TSA/透明日志证明某摘要在某时已存在 | 本机生成的issuedAt字段 |
| WORM | 在受控保留策略期间阻止覆盖/删除的存储约束 | 仅设置只读权限或保存一个SHA-256清单 |
| 证据保管链 | 记录采集、签署、移交、接收、验证、存储和访问事件的责任与证据链 | 手写CSV字段已被独立真实性验证 |

## 签名验证契约

1. 56.180的manifest.json保持不变；签名信封必须放在证据包目录之外，防止破坏56.180“未登记文件”检查。
2. DSSE payloadType固定为application/vnd.in-toto+json；签名消息采用DSSE v1 PAE，payload是in-toto Statement v1。
3. Statement subject指向robot-ot-evidence-bundle:<bundle_id>，digest.sha256是manifest.json确切原始字节流的SHA-256。
4. 接收端必须再次运行56.180完整性校验，然后读取签名信封，并只接受外置、独立固定SHA-256的trust policy。
5. keyid必须能映射至受信的Ed25519公钥；签名应通过该公钥验证；只接受status=ACTIVE且allowed_purposes包含指定purpose的密钥。
6. threshold按不同keyid计数，还必须拒绝重复signer_id；required_roles必须由通过验签的签署者角色覆盖。两人规则须映射到两个独立审批身份，而不是仅两把密钥。
7. 信任策略hash不允许从签名包本身读取后自我锚定；expected-policy-sha256必须由独立可信渠道提供。公钥、策略和私钥不得存入证据包。
8. DSSE keyid是不被认证的提示；不能将keyid直接作为信任依据。
9. 签署者issuedAt属于签署者自述时间；没有RFC3161 TSA token或Sigstore透明日志证明，不得标注为可信时间戳。
10. 有效签名证明对应私钥对声明的控制，不自动证明签署者法律身份、底层采集真实性、证据准确性或生产就绪。

## 密钥生命周期

- ACTIVE：当前允许签名和验签。
- REVOKED：泄露、误用或其他撤销原因；当前策略拒绝。
- RETIRED：密钥停止新签署；当前策略拒绝。
- 轮换：新旧keyid及生效窗口由独立策略版本管理；不得仅覆盖原公钥文件。
- 历史验签：若要在密钥退役/撤销后继续判断签署时状态，必须有可信时间戳/透明日志、当时信任策略快照和可审计的撤销事件时间；当前实现不提供该结论。

## WORM准入证据

不能把云平台“Object Lock/Immutable”名称当作验收证据。至少需要：资源账户/区域/桶或容器、对象版本ID、是否开启版本控制、Retention mode、锁定的保留期限、Legal Hold状态、Governance bypass权限清单、Compliance限制、对象删除/覆盖负向测试、只读回读hash、审计日志、复制/备份故障域、密钥与IAM策略复核。S3 Governance与Compliance模式安全保证不同；Azure time-based retention与legal hold分别记录。应用写入成功、HTTP 200或保留策略创建成功都不等同于完整WORM验收。

## 尚未执行

- 未创建或修改任何AWS/Azure云资源、bucket/container/object lock或legal hold。
- 未部署RFC3161 TSA、Sigstore Fulcio/Rekor、HSM、PKCS#11或外部身份目录。
- 未获得真实组织审批人目录、双人授权矩阵、证书撤销或密钥托管配置。
- 未使用真实机器人节点、Kubernetes、CRI/CSI、OT网络、真实现场证据或生产数据。
- decision不得提升为production release/readiness；production_release_authorized=false。
