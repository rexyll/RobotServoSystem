# 56.456 来源摘要：编码器采样时间戳、时钟同步与反馈时间对齐

## SRC-01-1359 — IEEE Std 1588-2019, Precision Clock Synchronization Protocol for Networked Measurement and Control Systems
- 官方标准目录页：https://standards.ieee.org/ieee/1588/6825/
- 访问日期：2026-12-20。
- 相关内容：IEEE 1588-2019 为 Active Standard，定义异构网络测量与控制系统的时钟同步协议，支持 profile，涉及 timing domain、网络映射、链路路径非对称校正及设备时钟同步。仅用于网络时钟同步架构背景，不表示任意系统可达到目录页列出的理论精度，也不等同于 encoder internal sampling trigger 精度。

## SRC-01-1360 — EtherCAT Technology Group, Distributed Clocks for High-Precision Synchronization
- 官方技术页：https://www.ethercat.org/en/technology.html
- 访问日期：2026-12-20。
- 相关内容：Distributed Clocks 通过参考时钟向 DC-capable nodes 同步本地时钟并补偿传播延迟；ETG 明确区分时钟同步和 cycle accuracy，并指出位置测量等距采样对差分速度计算的重要性。页面所述同步能力属于 EtherCAT DC 机制及适用系统条件，不对普通 EtherCAT device 或软件时间戳作保证。

## SRC-01-1361 — Beckhoff InfoSys, EtherCAT Distributed Clocks — default settings
- 官方页面：https://infosys.beckhoff.com/content/1033/ethercatsystem/2469102219.html
- 访问日期：2026-12-20。
- 相关内容：DC-capable ESC 可使用本地硬件时钟，支持同步输出或数据采集；页面说明并非所有 EtherCAT slave 都必须支持 DC，并列出 reference clock、持续同步、诊断信息与启动状态。具体 DC capability 与数值须按产品配置核实。

## SRC-01-1362 — Merry, van de Molengraft and Steinbuch, Velocity and acceleration estimation for optical incremental encoders
- 期刊：Mechatronics, 20(1), 2010, pp. 20–26.
- DOI：https://doi.org/10.1016/j.mechatronics.2009.06.010
- 出版方：https://www.sciencedirect.com/science/article/abs/pii/S0957415809001214
- 访问日期：2026-12-20。
- 相关内容：编码器量化误差经数值微分会显著影响速度/加速度；time stamping 同时使用 encoder events/counts 与高分辨率时刻，结合插值估计位置、速度、加速度。论文特定平台实验结果不作为本项目性能保证。

## SRC-01-1363 — Smeds and Lu, Effect of sampling jitter and control jitter on positioning error in motion control systems
- 期刊：Precision Engineering, 36(2), 2012, pp. 175–192.
- DOI：https://doi.org/10.1016/j.precisioneng.2011.09.002
- 出版方：https://www.sciencedirect.com/science/article/abs/pii/S014163591100136X
- 访问日期：2026-12-20。
- 相关内容：区分 feedback sampling event 与 controller output update event，分别讨论 sampling jitter 和 control jitter；提出简化离散模型并以 fast-tool servo 实验分析定位误差。用于误差分类和时序偏差来源背景，不把其平台具体 jitter 数值泛化为行业限值。

## SRC-01-1364 — Merry et al., Optimal higher-order encoder time-stamping
- 期刊：Mechatronics, 23(5), 2013, pp. 481–490.
- DOI：https://doi.org/10.1016/j.mechatronics.2012.10.011
- 出版方：https://www.sciencedirect.com/science/article/pii/S0957415813000731
- 访问日期：2026-12-20。
- 相关内容：通过 skip/delay 扩展 encoder time-stamping，改善有限事件缓存条件下的位置、速度和加速度估计；用于 time-stamped events 与观测窗口设计背景，不移植其算法参数或结果。
