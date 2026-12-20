# 56.482 来源摘要：RS-422 支线传播延迟与边沿时间

## SRC-01-1443 — Texas Instruments, AN-1031: TIA/EIA-422-B Overview, Rev. B
- 官方 PDF：https://www.ti.com/lit/an/snla044b/snla044b.pdf
- 修订：SNLA044B；January 2000 – Revised April 2013。
- 相关内容：§1 说明 RS-422 为 point-to-point / multidrop，不是 multipoint；多 drop 推荐 daisy-chain；§9 Stub Length（PDF 第 8 页）指出单程 stub propagation delay > 接入点 0%–100% transition time 的 1/8 时，stub 可能表现为 transmission line。
- 关键边界：TI 明确说明 1/8 边界并不精确，设计者可能采用略不同比例；transition time 应在 stub interconnect 处测量，使用更快的上升/下降边沿；主干电缆电容会使远离驱动器的边沿变慢；相同长度 stubs 应使用离驱动器最近处的指导长度作为全线最大值。
- 使用边界：仅作 RS-422 专题经验指导；不是标准强制限值、通用 pass/fail、信号完整性保证或实测结果。

## SRC-01-1444 — Analog Devices, AN-960: RS-485/RS-422 Circuit Implementation Guide
- 官方页面：https://www.analog.com/en/resources/app-notes/an-960.html
- 作者：Hein Marais；页面版本按在线发布内容访问。
- 相关内容：RS-422 为 simplex multidrop：一个 driver，最多 10 receivers；RS-422 多点应用应将终端放在电缆末端、靠近最后一个 receiver；多接收器结构与 RS-485 多驱动器 multipoint 结构不同。
- 使用边界：本专题仅引用 RS-422 拓扑背景；不得把 RS-485 的 32 UL、双端终端或多驱动器规则直接套用于 RS-422。
