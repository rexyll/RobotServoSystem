# 56.457 来源摘要：编码器反馈链路延迟与滤波群延迟

## SRC-01-1365 — Texas Instruments, Interface to Sin/Cos Encoders With High-Resolution Position Interpolation, TIDA-00176 Rev. B
- 官方设计指南：https://www.ti.com/lit/ug/tidua05b/tidua05b.pdf
- 修订：2025-03；访问日期：2026-12-20。
- 相关内容：第 10 页指出低通滤波可改善分辨率与抗噪，但会引入特定 propagation/group delay；第 11 页讨论模拟相位滞后、比较器迟滞与传播延迟如何使数字计数转换滞后于模拟输入；第 13 页给出具体接口示例的比较器传播延迟及相位延迟。所有数值均属于该 TI 参考设计，不可作为其他编码器或系统的通用规格。

## SRC-01-1366 — maxon, EPOS4 Application Notes, CCMC rel9611
- 官方 PDF：https://www.maxongroup.com/medias/sys_master/root/8884071235614/EPOS4-Application-Notes-Collection-En.pdf
- 版本：2021-03；访问日期：2026-12-20。
- 相关内容：第 2 章描述位置、速度、电流嵌套控制环，以及低通滤波器/速度观测器的选择；第 2-17 页给出该 EPOS4 产品的速度环 transport delay 说明；第 2-22/23 页用滤波器传递函数和 transport delay 构建特定产品示例。文档中的延迟数值只适用于对应产品配置与模型，不能移作本知识库的验收阈值。

## SRC-01-1367 — IEEE Robotics and Automation Society, RAS University, Sensors and Sensing
- 教育资料：https://www.ieee-ras.org/ras-university/?ras_page=docs%2Fchap2_sensing%2Fsensors-and-sensing.html
- 访问日期：2026-12-20。
- 相关内容：区分 sample/update rate、bandwidth 与 latency；说明滤波降低噪声的同时可能引入延迟，并给出 M 点 moving average 的线性相位群延迟关系。作为基础教学解释，不替代具体滤波器的离散频率响应和实测时序。

## 本专题建模限制
- Moving-average group delay 采用对称 boxcar FIR 的线性相位公式 `(M-1)Ts/2`。
- 对 IIR、非线性相位滤波器、编码器内部未知滤波和观测器，不从截止频率推测固定群延迟；必须使用经验证的频率相关群延迟/等效滞后数据或保持未配置。
- pipeline stage jitter bound 采用保守上界求和，不做未经证明的独立性统计合成。
- 观测到的 sample age 以 56.456 已映射到同一 reference clock 的时间戳为前提；如果 sample timestamp 已经代表滤波后有效时刻，必须设置语义标志，防止重复计入 filter delay。
- 仅合成数据和离线软件模型；不连接真实编码器、伺服、机器人、PLC、EtherCAT 或现场总线，不修改生产控制逻辑。
