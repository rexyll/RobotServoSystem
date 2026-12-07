# 机器人OT供应链、SBOM与固件来源可信性：官方资料摘要（56.151）

核验日期：2026-12-07。仅登记官方URL、版本/发布日期和摘要，不复制受版权保护全文。

## SRC-01-0862 — CISA/NSA/FBI及国际伙伴，2026 Minimum Elements for a Software Bill of Materials
公告：https://content.govdelivery.com/accounts/USDHSCISA/bulletins/422a7eb  
公告日期：2026-07-29。联合发布的2026版SBOM最低要素更新2021 NTIA基线，纳入2025公开征求意见反馈。新增/强化Component Hash、License、SBOM Tool Name、SBOM Generation Context，增强组件文档和分享实践，强调机器可处理格式。适用于软件类型总体；复杂AI/SaaS等可需要额外字段。来源：CISA官方公告。核验E1。

## SRC-01-0863 — CISA, 2025 Minimum Elements for a Software Bill of Materials
PDF：https://www.cisa.gov/sites/default/files/2025-08/2025_CISA_SBOM_Minimum_Elements.pdf  
2025版作为历史基线与2026版差异参考。其提出每个软件版本/更新关联SBOM，覆盖直接和传递依赖；2026版发布后不得将2025版标记为最新。来源：CISA官方PDF。核验E1。

## SRC-01-0864 — NIST SP 800-161 Rev.1 Update 1
官方页面：https://csrc.nist.gov/pubs/sp/800/161/r1/upd1/final  
DOI：https://doi.org/10.6028/NIST.SP.800-161r1-upd1  
Final；NIST页面标注包含截至2024-11-01的更新。提供组织/系统/产品服务多层级C-SCRM风险识别、评估和缓解方法。来源：NIST官方出版物目录。核验E1。

## SRC-01-0865 — NIST SP 800-218, SSDF v1.1
官方页面：https://csrc.nist.gov/pubs/sp/800/218/final  
DOI：https://doi.org/10.6028/NIST.SP.800-218  
Final：2022-02-03。软件开发生命周期安全实践；包含安全开发环境、组件发布溯源数据、软件安全要求/风险和设计决策追踪等实践。来源：NIST官方出版物。核验E1。

## SRC-01-0866 — NIST SP 800-218 Rev.1 / SSDF v1.2 Initial Public Draft
NIST SSDF publications：https://csrc.nist.gov/Projects/ssdf/publications  
状态：Draft，发布日期2025-12-17。不能将其标注为Final；本专题以SP 800-218 v1.1 Final为现行最终版基线，同时跟踪Rev.1草案。来源：NIST官方项目出版物列表。核验E1。

## SRC-01-0867 — NIST SP 1326, C-SCRM Due Diligence Assessment Quick-Start Guide
NIST C-SCRM出版物列表：https://csrc.nist.gov/Projects/cyber-supply-chain-risk-management/publications  
状态：Final，发布日期2026-07-08。用于供应商/产品/服务的C-SCRM尽调起点；属于Quick-Start Guide，不替代SP 800-161组织化C-SCRM计划。来源：NIST官方项目出版物列表。核验E1。

## 关联资料
- IEC 62443-4-1:2018：安全产品开发生命周期要求，SRC-01-0851。
- IEC 62443-4-2:2019：IACS组件技术安全要求，SRC-01-0852。
- IEC 62443-2-4:2023：IACS服务提供商集成/维护流程，SRC-01-0848。
- NIST SP 800-161 Rev.1 Update 1：本轮SRC-01-0864。
- NIST SP 800-218 SSDF v1.1：本轮SRC-01-0865。
- 56.149漏洞/补丁/远程维护和功能安全影响；56.150证据保全/可信恢复点/再资格验证。

## 工程解释边界
1. SBOM是软件组件清单，不是漏洞扫描报告、无漏洞证明、产品安全认证或安全功能验证报告。
2. SBOM必须绑定精确产品/软件/固件版本和构建/发布身份；空白或仅顶层产品名不是可用的完整SBOM。
3. 哈希只有在预期值来自独立可信渠道时才支持来源核验；哈希本身不证明供应商身份。
4. 数字签名验证证明签名链和签名内容符合指定策略，不证明代码无漏洞或安全功能行为正确。
5. CPE/PURL/CVE匹配必须结合精确版本、硬件修订、组件依赖、补丁回移和供应商公告，避免仅凭名称误报/漏报。
6. NIST SP 800-218 Rev.1 / SSDF v1.2在本次核验时仍为Draft；不得作为最终发布版本引用。
