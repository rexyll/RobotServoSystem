# Delta ASDA-A3-E EtherCAT 模式与 STO 边界

- 来源：SRC-01-0050；发布者：Delta Electronics
- 官方手册：https://filecenter.deltaww.com/Products/download/06/060201/Manual/DELTA_IA-ASD_ASDA-A3_UM_EN_20240124.pdf
- EtherCAT FAQ：https://www.deltaww.com/zh-TW/service-support/faq/2001
- 模式参数 FAQ：https://www.deltaww.com/zh-TW/service-support/faq/2537
- 获取日期：2026-12-04；证据等级 E1

ASDA-A3 系列手册区分本地基本模式和通信模式；A3-E 的 EtherCAT 配置、PDO timeout 和 STO 端子行为须按型号及专用手册核对。Delta FAQ 提醒 EtherCAT PDO Timeout 参数会影响通信超时告警判定。

术语陷阱：Delta 某些本地模式参数中的 PT 指 Position Terminal（外部脉冲位置命令）；CiA 402 中 PT 通常指 Profile Torque。缩写相同但含义不同。STO 接口存在不自动证明具体型号/选件达到目标安全等级，仍须查安全手册与证书。

仅保存摘要和官方 URL，不复制厂商手册全文。
