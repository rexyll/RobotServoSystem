# 伺服驱动器电流检测、隔离调理、PWM采样与过流保护：公开资料摘要

> 访问日期：2026-12-06。登记官方链接与资料范围，不复制标准或厂商手册全文。来源编号SRC-01-0686～0695。

## 1. TI — Current Sensing in Collaborative and Industrial Robotic Arms
- URL：https://www.ti.com/lit/pdf/SBOA555
- 来源ID：SRC-01-0686；SBOA555B，2022-11发布、2023-07修订；E1（制造商应用简报）。
- 比较机器人高侧、相内和低侧电流检测；相内直接对应相电流但承受高dv/dt共模跃变，低侧成本低但存在短路诊断盲区。机器人电压/电流等级仅为应用分类示例。

## 2. TI — Current Sensing in Mobile Robots
- URL：https://www.ti.com/lit/ab/sboa554/sboa554.pdf
- HTML：https://www.ti.com/document-viewer/lit/html/SBOA554
- 来源ID：SRC-01-0687；SBOA554，2022-11；E1（制造商应用简报）。
- 介绍移动机器人BLDC相电流测量、inline/low-side/high-side拓扑权衡及电流测量对转矩纹波/效率的影响。

## 3. TI — Low-Drift, Precision, In-Line Motor Current Measurements With PWM Rejection
- URL：https://www.ti.com/document-viewer/lit/html/SBOA160
- PDF：https://www.ti.com/lit/ab/sboa160d/sboa160d.pdf
- 来源ID：SRC-01-0688；SBOA160D，2016-07发布、2023-04修订；E1（制造商应用简报）。
- 分析PWM共模阶跃引起AFE输出glitch、CMRR和恢复时间以及内部PWM rejection。文章中的调制频率/放大器带宽为应用讨论示例，不是伺服统一规范。

## 4. TI — AMC3302 isolated amplifier datasheet
- URL：https://www.ti.com/lit/ds/symlink/amc3302.pdf
- 产品页：https://www.ti.com/product/AMC3302
- 来源ID：SRC-01-0689；SBASA11B，2020-08发布、2021-07修订；E1（器件数据表）。
- 隔离分流测量案例：±50mV输入、固定增益41、集成隔离DC/DC、差分输出和诊断引脚。参数仅适用于AMC3302规定条件；器件级绝缘认证不代表整块PCB和整机已完成绝缘协调。

## 5. TI — INA381 Current Sense Amplifier With Integrated Comparator
- URL：https://www.ti.com/lit/ds/symlink/ina381.pdf
- 产品页：https://www.ti.com/product/INA381
- 来源ID：SRC-01-0690；SBOS848B，2017-12发布、2019-10修订；E1（器件数据表）。
- 分流放大器+开漏比较器、透明/锁存告警和26V共模输入范围案例。比较器器件延迟不等于整机故障清除时间。

## 6. Infineon — TLI4971 High Voltage General Purpose Drive with Hall-Effect Current Sensor
- URL：https://www.infineon.com/de/gated/infineon-tli4971-electricdrive-an-applicationnotes-v01-00-en
- 官方文档镜像PDF：https://www.mouser.com/pdfDocs/Infineon-TLI4971_ElectricDrive_AN-ApplicationNotes-v01_00-EN.pdf
- 来源ID：SRC-01-0691；V01.00，2019-05-03；E1（制造商参考设计/应用说明）。
- Hall传感器参考设计涉及隔离协调、PCB布局、供电、EMI/EMC、杂散场和信号调理；滤波会影响控制环带宽。

## 7. Infineon — TLI4971-A075T5-E0001 current sensor
- URL：https://www.infineon.com/part/TLI4971-A075T5-E0001
- 来源ID：SRC-01-0692；访问日期：2026-12-06；E1（制造商产品页）。
- 具体订货号列出无磁芯高精度磁电流传感、自诊断、快速OCD输出及带宽/隔离指标，只作该具体订货号示例。

## 8. LEM — Hall Effect Current Sensors
- URL：https://www.lem.com/en/hall-effect-current-sensors
- 来源ID：SRC-01-0693；访问日期：2026-12-06；E1（制造商技术页面）。
- 解释Hall开环与闭环/零磁通补偿原理及性能权衡。磁通门技术分类另见：https://www.lem.com/en/current-sensors 和 https://www.lem.com/en/innovations。

## 9. LEM — LAH 100-P closed-loop Hall current transducer
- URL：https://www.lem.com/en/product-list/lah-100p
- 数据表：https://www.lem.com/sites/default/files/products_datasheets/lah-100-p-v15.pdf
- 来源ID：SRC-01-0694；版本15，2025-10-27；E1（制造商产品页/数据表）。
- 100ARMS闭环Hall案例；电流输出型传感器必须按数据表的电流、供电和温度条件选择测量负载RM。

## 10. Analog Devices — AN-1267 Motor Control Feedback Sample Timing
- URL：https://www.analog.com/en/resources/app-notes/an-1267.html
- 来源ID：SRC-01-0695；访问日期：2026-12-06；E1（制造商应用说明）。
- 描述传感器到ADC信号调理、PWM同步硬件触发、同时采样、ADC转换、DMA和IRQ数据就绪。示例时序只适用于对应芯片/时钟配置。

## 补充控制环时序参考
- Microchip MCAF：https://microchiptech.github.io/mcaf-doc/8.0.1/algorithms/foc/tuning.html
- 文档明确sample-to-update delay是从ADC采样到基于样本更新PWM占空比的时间，会限制高带宽电流环稳定性。该延迟依赖目标MCU/ADC/DMA/中断/PWM更新机制。

## 应用边界
1. 传感器、放大器和比较器带宽/延迟/隔离/精度绑定订货号及测试条件。
2. CMRR、CMTI、PWM rejection、带宽和settling time不可互相替代。
3. ADC转换完成、DMA结束、ISR读取和PWM更新生效时刻不同；控制环分析应使用实际sample-to-update delay。
4. 低侧/单DC-link方案必须分析采样窗口与相电流重构；母线监视不等于相电流反馈。
5. 传感器共享给闭环和OCP路径时，硬件保护独立性必须通过故障注入验证。
