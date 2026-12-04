# TI 电流检测与 PWM 共模抑制资料摘要

- 发布者：Texas Instruments
- 资料：Current-sensing solutions；SBOA160 In-Line Current Sensing；SBOA170 Current Sensing Signal Chain；TIPD165 Isolated, Shunt-Based Current Sensing Reference Design
- 官方链接：
  - https://www.ti.com/en-us/technologies/current-sensing-solutions
  - https://www.ti.com/document-viewer/lit/html/sboa160
  - https://www.ti.com/document-viewer/lit/html/SBOA170
  - https://www.ti.com/tool/TIPD165
- 获取日期：2026-12-04
- 工程摘要：分流电阻产生差分电压，AFE 放大后送 ADC；在线相电流测量承受 PWM 快速共模跃迁，需关注 CMRR 与 PWM rejection；隔离方案可采用隔离放大器/隔离调制器与 MCU/ADC。单/双/三分流拓扑需结合 PWM 有效采样窗口。
- 适用边界：参考设计和器件指标只适用于相应拓扑/型号，不能直接当作所有伺服驱动器的统一规格。
- 版权说明：仅保存链接、元数据和摘要，不复制应用笔记或设计文件全文。
