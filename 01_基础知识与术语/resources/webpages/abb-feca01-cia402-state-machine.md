# ABB FECA-01：CiA 402驱动状态机资料摘要

- 官方资料：ABB FECA-01 EtherCAT adapter module User's manual
- 文档编号/版本：3AUA0000068940 Rev F；生效日期 2018-12-24
- 原始链接：https://library.e.abb.com/public/b972c703e2aa42cd80ffd7fc6822f434/EN_FECA_01_UM_F_A4.pdf
- 访问日期：2026-12-05
- 对应来源：SRC-01-0493

## 核对要点
- 第7章覆盖CANopen device profile CiA 402、Device control state machine、运行模式、控制字和状态字。
- 控制字bit 7用于Fault Reset，bit 3用于Enable Operation，bit 2用于Quick Stop，bit 1用于Enable Voltage，bit 0用于Switch On；命令组合对应不同状态转换。
- 手册列出Shutdown、Switch On、Disable Voltage、Quick Stop、Disable Operation、Enable Operation和Fault Reset命令。
- 该手册明确指出其他控制字位（包括模式相关位和Halt）也可能影响驱动运行。
- ABB Drives communication profile另有独立控制字/状态字章节，不能把其专用配置文件语义与CiA 402直接混用。

## 使用边界
这是FECA-01适配模块及其支持驱动器的产品手册。命令值、状态转换、功率级动作及扩展位必须结合具体ABB驱动器型号和参数配置核对。摘要不替代手册原文。
