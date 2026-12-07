# 多轴安全停止时序预算与优先级仲裁：官方资料摘要（56.141）

访问日期：2026-12-07。仅记录标准目录、公开摘要和制造商安全手册/应用知识库，不复制受版权保护的标准全文。

## 沿用 SRC-01-0790 — IEC 61800-5-2:2016+AMD1:2026 CSV
官方页面：https://webstore.iec.ch/en/publication/117563

- IEC官方目录列Edition 2.1，发布日期2026-10-30，状态Valid。
- 该产品标准规范PDS(SR)设计、开发、集成和验证；驱动安全子功能作为机器SCS子系统使用。
- 驱动器符合性和子功能响应时间数据不替代整机/机器人应用的风险评估、端到端响应时间、停止距离和机器应用验证。

## 沿用 SRC-01-0103 / SRC-01-0793 — IEC 60204-1:2016+AMD1:2021 CSV
官方页面：https://webstore.iec.ch/en/publication/71256

- Edition 6.1，2021-09-15发布，涵盖机器电气设备、PDS、STO、急停和控制电路等要求。
- IEC官方目录同时列Edition 7.0在制定阶段，预计2028-04-28出版；截至访问日仍以已发布Edition 6.1作为当前已发布版依据。
- Stop Category定义与IEC 61800-5-2驱动安全子功能属于不同层次，需按机器电气和驱动产品标准分别核对。

## 沿用 SRC-01-0796 / SRC-01-0797 — ISO 10218-1:2025 / ISO 10218-2:2025
官方页面：
- https://www.iso.org/standard/73933.html
- https://www.iso.org/standard/73934.html

- 两份标准均于2025-02发布；第1部分关注工业机器人本体，第2部分覆盖机器人应用/机器人单元集成、调试、运行、维护和退役。
- 组级安全停止时间/停止距离必须根据实际机器人及应用风险评估和最不利工况验证，不能只看单一驱动器停止时间。

## 沿用 SRC-01-0156 — ETG.2200 EtherCAT Implementation Guide V3.2.3
官方PDF：https://www.ethercat.org/download/documents/ETG2200_V3i2i3_G_R_EtherCATImplementationGuide.pdf

- FSoE MainInstance与SubInstance建立连接；MainInstance可管理多个SubInstance。
- 两端watchdog监测完整传输路径；协议通过会话号、序列号、唯一连接标识、watchdog和CRC检测通信错误。
- 普通从属总线作为Black Channel；其网络接口/ASIC不因此成为独立安全完整性通道。
- 该指南描述协议机制，不给目标控制器/驱动器的通用固定响应时间。

## SRC-01-0812 — Siemens SINAMICS S210 Commissioning Manual, Safety Integrated (2025-07)
官方PDF：
https://cache.industry.siemens.com/dl/files/346/109994346/att_1340706/v1/S210_MC_SI_commis_man_0725_en-US.pdf

- 第5章说明S210的SS1/SS1E和STO安全功能。
- SS1包含驱动自主制动及随后STO；变体包括SAM、SBR和定时延迟。手册指出某些定时OFF3斜坡并不一定受到安全监控。
- 该手册代表特定S210产品/固件/参数，不可把具体时间或行为直接移植到Delta或其他品牌伺服。
- 工程价值：SS1制动、监控和STO触发可能存在并发/条件时序，预算应按实际设备时间图核算。

## SRC-01-0813 — Lenze Application Knowledge Base, “Setting the FSoE watchdog time and calculation of the reaction time”
官方页面：https://www.lenze.com/en-de/application-knowledge-base/article/280019/1

- Lenze说明其FSoE watchdog/反应时间计算考虑输入滤波、输入模块、安全PLC、输出模块和FSoE通信处理时间。
- 文章引用ETG规范章节9.3.2/9.3.3的watchdog和最大反应时间方法，指出产品手册的通信处理倍数与ETG规范示例可能存在实现差异。
- 文中的20%预留和通信倍数为Lenze具体实现示例，不是所有FSoE设备的统一参数。
- 工程价值：拿到实际输入/输出模块、Safety PLC、FSoE端点和传输周期的最大处理时间，而不是用单个EtherCAT周期代替整条安全响应时间。

## 工程结论
1. 将响应时间分为输入、逻辑、FSoE、驱动安全功能和机械停止/保持等独立证据阶段。
2. 串行阶段求和；同一时序点必要并行操作取最大值；多轴并行支路取最慢必需轴。
3. SS1-t的STO触发时间并不是机械停止时刻；完整机械停止时间必须根据实际运动与制动动态确定。
4. 停止请求优先级是项目风险评估/SRS映射，不是通用固定排序。
5. 新版次、具体产品证书、固件和参数版本必须绑定到每个时间数值及验证文件。
