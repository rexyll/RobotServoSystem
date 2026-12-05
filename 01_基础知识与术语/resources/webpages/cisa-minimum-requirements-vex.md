# CISA — Minimum Requirements for Vulnerability Exploitability eXchange (VEX)

- 官方 PDF：https://www.cisa.gov/sites/default/files/2023-04/minimum-requirements-for-vex-508c.pdf
- 发布日期：2023-04
- 版本：VEX data element requirements 1.0.0
- 访问日期：2026-12-05
- 来源编号：SRC-01-0394

## 核心内容
VEX 是机器可读的信息，用于表达某产品或组件相对于特定漏洞的状态。文档包含元数据和至少一条 VEX 声明；声明应关联漏洞标识和产品标识，并提供状态。核心状态为：
- not_affected：产品不受该漏洞影响；
- affected：产品受该漏洞影响；
- fixed：产品已修复；
- under_investigation：正在调查。

not_affected 声明应提供 justification 或 impact_statement，理由可包括组件不存在、易受攻击代码不存在、代码不在执行路径、攻击者无法控制相关代码或已有内联缓解措施。文档还强调作者身份、时间戳、文档/声明标识和真实性的重要性。

## 对机器人伺服知识库的映射
- 对控制器、驱动器固件、工程软件和网关建立产品级 VEX 声明。
- 将 VEX 产品标识映射到具体型号、硬件修订、固件分支和发布版本。
- not_affected 必须附带可核验的构建、代码路径、配置或厂商分析证据。
- VEX 状态变更保留历史记录，不覆盖旧声明。

## 适用边界
该文件说明最低数据要求，不是正式标准制定流程的产物，也不代表 CISA 强制政策。VEX 不要求必须与 SBOM 绑定；实际交换格式可采用 CSAF VEX、OpenVEX、CycloneDX 或 SPDX 的相应能力，但需验证语义映射。
