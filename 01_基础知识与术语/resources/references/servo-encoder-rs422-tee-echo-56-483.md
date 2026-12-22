# 56.483 来源摘要：RS-422 T 形接点与支线首回波

## SRC-01-1445 — Texas Instruments, AN-1031: TIA/EIA-422-B Overview, Rev. B
- 官方 PDF：https://www.ti.com/lit/an/snla044b/snla044b.pdf
- 修订：SNLA044B；January 2000 – Revised April 2013。
- 访问日期：2026-12-22。
- 相关内容：§9 Stub Length（PDF 第 8 页）：支线末端负载阻抗通常大于支线特性阻抗，因而产生正电压反射；TI 指出该反射沿主干两个方向传播，反射是时间相关事件；Figure 9 展示 stub reflections。
- 还用于核对：RS-422 多点建议 daisy-chain；RS-422 接收器输入阻抗与支线阻抗典型量级。
- 使用边界：厂商应用说明，不把其图示转写成未经验证的实际设备波形；本专题解析为理想三端口 T 接点模型。

## SRC-01-1446 — Signal Integrity Journal, “Resonant Test Structures: Primer and Signal Integrity Applications”
- 作者：Alfred P. Neves；发布日期 2016-09-17。
- URL：https://www.signalintegrityjournal.com/articles/194-resonant-test-structures-primer-and-signal-integrity-applications
- 访问日期：2026-12-22。
- 相关内容：Transmission Line Resonators 段落及 Figures 15–17 讨论 T-junction 阻抗不连续、开路 stub 端正反射，以及回波返回 T 接点后分流到输出和输入端的过程。
- 使用边界：用于物理过程的定性交叉核对；幅值系数由本专题按三端口边界条件独立推导。

## SRC-01-1447 — University of Texas at Austin, “Traveling Waves”, Exercise 6.7
- URL：https://farside.ph.utexas.edu/teaching/315/Waves/node49.html
- 访问日期：2026-12-22。
- 相关内容：三条同特性阻抗传输线的 T 接点，在一条线上入射时，反射功率比例为 1/9，两条分支的传输功率比例各为 4/9。功率比例对应电压幅值系数的平方；因此相同阻抗三端口的电压反射系数幅值为 1/3，电压传输系数为 2/3。
- 使用边界：教学推导用于独立交叉检查；不替代厂商器件数据或 RS-422 标准。

## 计算假设
- 各线使用实数、频率无关、无损特性阻抗；接点为理想三端口公共节点。
- 采用电压行波反射/传输系数，所有端口阻抗均指差分模式。
- 不考虑有限边沿频谱、损耗、色散、连接器寄生、源端/主干终端反射和其他支线。
- 模型只输出首回波与下一轮循环系数，不把它称为完整多次反射仿真。
