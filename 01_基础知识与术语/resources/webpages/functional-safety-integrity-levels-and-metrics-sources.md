# 功能安全等级、架构类别与危险失效度量来源摘要（56.188）

> 核对日期：2026-12-09  
> 用途：术语边界、标准版次和官方公开范围摘要。本文不复制受版权保护标准全文，也不构成合规解释或计算报告。

## 1. IEC 61508：术语与运行模式

### IEC 61508-1:2010

- 官方目录：https://webstore.iec.ch/en/publication/5515
- Edition 2.0，发布日期2010-04-30；访问时目录列为Valid。
- IEC 61508-1:2026 Edition 3.0预发布页：https://webstore.iec.ch/en/publication/117296
- 截至访问日，2026版为PRV/CFDIS，页面预计正式发布日期2027-01-22；不得把预发布/最终草案当作已发布最终版。

### IEC 61508-4:2010

- 官方目录：https://webstore.iec.ch/en/publication/5518
- Edition 2.0，发布日期2010-04-30；该部分提供IEC 61508第1～7部分使用的术语定义和缩写。
- IEC 61508-4:2026预发布页：https://webstore.iec.ch/en/publication/117299
- 截至访问日为PRV/CFDIS，页面预计正式发布日期2027-01-22；正式出版后需重新复核术语和版次。

### IEC 61508-6:2010

- 官方目录：https://webstore.iec.ch/en/publication/5520
- Edition 2.0，发布日期2010-04-30。
- 官方目录摘要列明Annex B硬件失效概率计算示例、Annex C诊断覆盖率计算示例、Annex D硬件共因失效量化方法。
- 这是应用指导，不应把附录示例当作目标伺服系统已经计算或验证。

## 2. 机器领域标准

### ISO 13849-1:2023

- 官方目录：https://www.iso.org/standard/73481.html
- Edition 4，2023-04，状态Published。
- 官方范围摘要：对执行安全功能的SRP/CS设计与集成提供方法；适用于high demand和continuous modes；明确不适用于low demand mode；标准不指定具体应用安全功能或PLr。
- 本轮用其支持PL/PLr、SRP/CS Category、MTTFd和DCavg的术语语境。具体计算必须查受控标准全文。

### IEC 62061:2021+AMD1:2024+AMD2:2026 CSV

- 官方合并版：https://webstore.iec.ch/en/publication/112847
- AMD2单独目录：https://webstore.iec.ch/en/publication/92835
- Edition 2.2，IEC页面列AMD2发布日期2026-03-20。
- 机器安全相关控制系统设计、集成与验证标准。与ISO 13849-1是不同标准路线，需分别遵循各自架构、子系统、验证及定量规则。

### IEC 61800-5-2:2016+AMD1:2026 CSV

- 官方目录：https://webstore.iec.ch/en/publication/117563
- Edition 2.1。本轮仅复用其驱动安全相关电力驱动系统子功能范围，不将其低需求PFDavg支持作推断。

## 3. PFH与PFDavg的产品文档交叉参考

Siemens SIMATIC Safety V21页面：

https://docs.tia.siemens.cloud/r/en-us/v21/simatic-safety-configuring-and-programming/operation-and-maintenance/pfdavg-and-pfh-values?contentId=V9KeDfwChuKwA6kKi2srZA

- 页面版本V21，发布日期2026-05。
- 按IEC 61508:2010，将PFDavg列于低需求模式，将PFH列于高需求或连续模式，并给出特定产品的失效指标数据。
- 表格数值受到具体CPU/I/O、任务时间、修复时间、海拔、温度和功能组合条件约束；不得跨厂商、产品型号、配置和任务剖面外推。
- 页面使用PFH = Average frequency of a dangerous failure per hour [h⁻¹]，支持本轮将PFH定义为频率而不是每小时概率。

## 4. 既有来源复用

- SRC-01-0790：IEC 61800-5-2:2016+AMD1:2026 CSV。
- SRC-01-0808：IEC 61508-6:2010 Annex B/C/D公开摘要。
- SRC-01-0836：IEC 62061:2021+AMD1:2024+AMD2:2026 CSV。
- SRC-01-0840：ISO 13849-1:2023官方范围/状态。
- 本轮新增SRC-01-0999（IEC 61508-4）、SRC-01-1000（Siemens V21）、SRC-01-1001（IEC 61508-1）。
- 具体产品参数、证书、适用条件应核对目标型号和安全手册；标准全文受版权保护，不在本库复制。
