# 陷波滤波器定义与伺服共振应用来源核验（2026-12-09）

## 1. 通用定义来源

**SRC-01-1003 — MathWorks, Design Peak and Notch Filters（R2026b）**

https://www.mathworks.com/help/dsp/ug/design-of-peaking-and-notching-filters.html

官方DSP文档说明peak/notch滤波器可在指定频率保留或消除/衰减对应的信号分量；设计参数包括目标频率以及3-dB带宽或Q factor。此来源适合支持陷波滤波器的一般频率选择特性和设计维度，不提供机器人伺服的固定陷波频率、深度或宽度建议。

**SRC-01-0079 — MathWorks Kalman Filter/State Estimation文档**

既有来源注册指向Kalman Filter和State Estimation，支持状态估计、模型与噪声协方差等概念，不是陷波滤波器设计的直接来源。因此56.191将其从RBS-TERM-0157直接source_id列表中移除；该来源继续供相关状态估计词条使用，不删除源注册记录。

## 2. 伺服共振实现示例

**SRC-01-0454 — Mitsubishi Electric MR-J5 User's Manual (Adjustment)**

官方手册链接：https://dl.mitsubishielectric.com/dl/fa/document/manual/servo/sh030306eng/sh030306engj.pdf

手册第4.2节将machine resonance suppression filter明确说明为notch filter：在特定频率降低增益以抑制机械系统共振，并提供中心/陷波频率、notch depth和notch width设置。产品手册还警告，过深或过宽的陷波可能增加伺服系统相位延迟并使振动恶化。此为MR-J5具体产品行为和设置说明，不能泛化为所有厂商、所有控制器结构或不同采样频率下的固定参数。

## 3. 与普通阻带滤波器及其它伺服滤波路径的边界

- 陷波滤波器是具有较窄衰减带的阻带滤波器子类；任意宽频阻带滤波器不应自动登记为Notch filter。
- 陷波中心频率、宽度/Q值和深度是不同设计量；不能只记录一个“共振抑制等级”而丢失频响信息。
- 在伺服系统中需说明它位于命令路径、反馈路径还是控制器补偿器中；同一个滤波器名不意味着相同的控制路径或闭环效应。
- Mitsubishi MR-J5资料将Machine resonance suppression filter与Command notch filter分开介绍；这说明应区分滤波器部署路径和具体产品功能名称。
- 过深/过宽的陷波可增加相位延迟并恶化振动，调参应依据目标系统频响和稳定性裕度；产品示例不替代目标轴实测/验证。

## 4. 56.191术语治理关联

- 规范主条目：RBS-TERM-0157「陷波滤波器 / Notch filter」。
- 历史映射：RBS-TERM-0941 → RBS-TERM-0157。
- 通用定义来源：SRC-01-1003（MathWorks R2026b）。
- 产品实现来源：SRC-01-0454（Mitsubishi MR-J5），仅作厂商/型号实现例。
- SRC-01-0455/0456/0457保留在历史0941行，作为Yaskawa/Rockwell自动整定或共振处理背景，不迁移为通用陷波定义直接依据。
- 未运行目标伺服频响测试、闭环稳定性分析或实机陷波参数标定。
