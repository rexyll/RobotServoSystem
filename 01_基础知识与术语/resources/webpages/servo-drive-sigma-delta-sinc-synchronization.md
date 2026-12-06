# 伺服驱动器隔离式Σ-Δ电流采样、Sinc滤波与PWM同步：公开资料摘要

> 访问日期：2026-12-06。保留官方链接、元数据和本项目技术摘要；不复制受版权保护的厂商手册全文。对应来源SRC-01-0696～0700。

## 1. Analog Devices — Part 1: Optimized Sigma-Delta Modulated Current Measurement for Motor Control
- URL：https://www.analog.com/en/resources/analog-dialogue/articles/optimized-sigma-delta-modulated-current-measurement-for-motor-control.html
- 来源ID：SRC-01-0696；Analog Dialogue，Jens Sorensen、Dara O’Sullivan、Shane O’Meara；访问日期2026-12-06；E1（制造商技术文章）。
- 说明隔离Σ-Δ ADC输出高速1-bit位流，后接Sinc滤波和抽取得到多位数据。讨论Sinc³冲激响应是历史时间窗口加权平均，理想群延迟1.5个抽取周期、阶跃建立时间3个抽取周期，以及PWM纹波混叠和冲激响应中心对齐。
- 文中20MHz调制器时钟、DR=256、10kHz PWM和14 ENOB是其仿真案例参数，不是机器人伺服统一推荐值。

## 2. Analog Devices — Part 2: Optimized Sigma-Delta Modulated Current Measurement for Motor Control
- URL：https://www.analog.com/en/resources/analog-dialogue/articles/optimized-sigma-delta-modulated-current-measurement-for-motor-control-part-2.html
- 来源ID：SRC-01-0697；Analog Dialogue，Jens Sorensen、Shane O’Meara、Dara O’Sullivan；访问日期2026-12-06；E1（制造商技术文章）。
- 提出flushing Sinc结构：保持调制器时钟连续，使用PWM同步事件清理/控制数字滤波状态，提前1.5个抽取周期启动滤波并在3个抽取周期后捕获完整输出。讨论FPGA/HDL积分器、差分器额外流水延迟及三相伺服测试。
- 测试平台为文章作者的特定Zynq-7020三相伺服驱动，结果不可推广为所有MCU、FPGA或Sinc实现的性能保证。

## 3. Texas Instruments — AMC1306x datasheet Rev. D
- URL：https://www.ti.com/document-viewer/AMC1306E25/datasheet
- PDF：https://www.ti.com/lit/ds/symlink/amc1306e25.pdf
- 来源ID：SRC-01-0698；SBAS734D，2017-03发布、2026-08修订；访问日期2026-12-06；E1（制造商数据表）。
- 说明AMC1306x二阶Σ-Δ调制器、1-bit输出位流、外部CLKIN及数字滤波使用。数据表表征采用Sinc³、OSR=256和16-bit输出字宽；仅适用于指定器件和测试条件。
- 产品页：https://www.ti.com/product/AMC1306E25；产品参数须以具体订货号数据表为准。

## 4. Texas Instruments — Clock Edge Delay Compensation With Isolated Modulators Digital Interface to MCUs
- URL：https://www.ti.com/lit/an/sbaa607a/sbaa607a.pdf
- 来源ID：SRC-01-0699；SBAA607A，2023-12发布、2024-01修订；Gizem Yuece、Alex Smith、Martin Staebler；E1（制造商应用说明）。
- 讨论隔离Σ-Δ调制器与MCU之间的DOUT/CLKIN时序、setup/hold限制、PCB/缓冲器传播延迟差，以及软件相位延迟、硬件相位延迟、时钟回送和时钟反相等补偿方法。适用性与接口和具体器件配置相关。

## 5. Texas Instruments — C2000 F2838x SDFM Driverlib API Guide
- URL：https://software-dl.ti.com/C2000/docs/C2000_driverlib_api_guide/f2838x/build/html/modules/sdfm.html
- 来源ID：SRC-01-0700；Driverlib API Guide v5.04.00.00；访问日期2026-12-06；E1（芯片厂商在线API参考）。
- 显示特定器件系列SDFM的主数据滤波器、Comparator Filter、抽取比、PWM同步、Wait-for-Sync、FIFO、阈值事件和调制器状态API。枚举值描述与滤波阶数需核对，外设型号/修订版和SDK版本不可混用。
- 页面不构成目标系统硬件Trip路由证明；Comparator Filter阈值/中断与独立安全关断之间仍需检查实际硬件连接和响应时间。

## 使用边界
1. 隔离Σ-Δ ADC输出位流，必须经数字滤波/抽取，不能把单bit状态直接当作FOC相电流。
2. 群延迟、建立时间、滤波输出数据率和端到端sample-to-PWM-update延迟属于不同量。
3. Sinc³的1.5/3抽取周期关系不可推广至其他阶数、不同滤波器或具有额外流水线的实现。
4. PWM同步信号、Wait-for-Sync、滤波状态复位和冲激响应中心对齐不是同一语义。
5. Comparator Filter即使位于外设硬件中，也必须证明门限、抽取窗口、事件路由和功率器件关断总时序满足目标要求。
6. 应将原厂数据表值、应用文章试验值与目标系统实测值分别记录。
