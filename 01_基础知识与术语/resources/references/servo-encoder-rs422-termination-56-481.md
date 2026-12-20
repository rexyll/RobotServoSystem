# 56.481 来源摘要：RS-422 终端与差分负载

## SRC-01-1440 — Texas Instruments, AM26C31 Quadruple Differential Line Driver, datasheet Rev. P
- 官方 PDF：https://www.ti.com/lit/ds/symlink/am26c31.pdf
- 修订：SLLS103P；2024-03 修订。
- 相关内容：§5.6 对 AM26C31Q/M 在 R_L=100 Ω 条件下规定 V_OD 最小 2 V；§8.1 说明仅有一个 driver，若使用终端应放在电缆末端、靠近最后一个 receiver，RT 应在电缆特性阻抗 ±20% 范围，示例对 100 Ω 电缆采用约 80–120 Ω。
- 使用边界：§8.1 为应用指导，非任意电缆的保证误差；VOD 最低值仅在表中规定测试条件下使用，不从单一测试点外推到更重负载。

## SRC-01-1441 — Texas Instruments, AN-457: High Speed, Low Skew RS-422 Drivers and Receivers Solve Critical System Timing Problems
- 官方 PDF：https://www.ti.com/lit/an/snla148a/snla148a.pdf
- 修订：SNLA148A；2013-04 修订。
- 相关内容：§3/图 2 区分驱动端与负载端、可选终端 RT、线缆及 VGROUND；§5.1 对驱动器的平衡电压源和差分输出作说明；§5.2 说明接收阈值和共模范围。
- 使用边界：应用说明用于解释标准接口拓扑和概念；实际设计以实际器件数据手册、线缆参数和系统验证为准。

## SRC-01-1442 — Texas Instruments, AM26C32 Quadruple Differential Line Receiver, datasheet Rev. M
- 官方 PDF：https://www.ti.com/lit/ds/symlink/am26c32.pdf
- 修订：SLLS104M；2023-10 修订。
- 相关内容：§5.6 给出输入电阻 ri 最小 12 kΩ，测试定义为 one input to ground；该项只作输入模型数据来源，不能直接当作整个 A/B 差分对的阻抗。
- 使用边界：若工程模型采用 2×ri 推导差分支路，须明确说明两输入分别通过对称电阻回到共同参考地的等效假设；更优先使用器件或模块明确给出的 differential input resistance guarantee。
