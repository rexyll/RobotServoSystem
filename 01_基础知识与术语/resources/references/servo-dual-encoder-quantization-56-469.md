# 56.469 来源摘要：双编码器分辨率与差分量化误差

## SRC-01-1408 — maxon Support, Which encoder resolution should be chosen?
- URL: https://support.maxongroup.com/hc/en-us/articles/360015546480-Which-encoder-resolution-should-be-chosen
- 作者/日期：Jürgen Wagenbach；2022-09-20；访问日期：2026-12-20。
- 相关段落：Velocity control、Position control、Digital incremental encoder's actual resolution。
- 用途：解释编码器分辨率对速度量化噪声/低速估计的影响；说明增量 A/B 正交解码 x4 后有效计数为 cpt 的四倍；举例说明 500 cpt 电机编码器对速度控制的低速适用范围以及定位分辨率经验规则。
- 限制：文中的 cpt/速度适用建议是 maxon 产品应用经验，不是所有驱动器的通用精度/性能门槛。

## SRC-01-1409 — Texas Instruments, Using the Capture Units for Low Speed Velocity Estimation on a TMS320C240, Application Report SPRA363
- URL: https://www.ti.com/lit/an/spra363/spra363.pdf
- 访问日期：2026-12-20；相关位置：Equation 1/2，印刷页 7–8。
- 用途：对比固定周期位置差分 x(k)-x(k-1) 与按编码器边沿周期/时间间隔估速；指出固定周期差分分辨率受编码器位置 LSB 与采样周期共同限制，并给出低速示例。
- 限制：报告针对特定 TMS320C240 接口与算法示例；本专题只引用离散估速原理，不移植其硬件/固件实现。

## SRC-01-1410 — Velocity and acceleration estimation for optical incremental encoders
- Publisher: Expert Systems with Applications / ScienceDirect.
- URL: https://www.sciencedirect.com/science/article/pii/S0957415809001214
- 访问日期：2026-12-20。
- 相关内容：时间戳法、位置计数采样量化误差、以历史编码器事件拟合多项式重建位置并求速度/加速度。
- 用途：说明事件时间戳/多项式重建可以与固定周期计数差分采用不同估计机制；本专题的公式不覆盖这些方法。
- 限制：不复现论文算法或其性能结果。

## SRC-01-1411 — maxon, EPOS4 Application Notes Collection, Section 9.5 Proper Use of Dual Loop Control, print pages 9-110 to 9-111, Edition November 2018
- URL: https://www.maxongroup.com/medias/sys_master/root/8834325446686/EPOS4-Application-Notes-Collection-En.pdf
- 访问日期：2026-12-20。
- 用途：说明双环性能仍受电机/传动系统整体能力限制，并强调主编码器分辨率不应低于辅助编码器；用于两编码器分辨率协同配置背景。
- 限制：是 EPOS4 特定的应用说明，不能直接当作通用的“主编码器必须更高”标准或跨品牌强制条件。
