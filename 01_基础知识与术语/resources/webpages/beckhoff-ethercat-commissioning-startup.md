# Beckhoff EtherCAT Commissioning — 启动顺序摘要

- 原始资料：https://infosys.beckhoff.com/content/1033/el500x/1037004555.html
- 来源ID：SRC-01-0514；访问日期：2026-12-05。
- 核心内容：EtherCAT从站启动通常由主站按INIT、PREOP、SAFEOP、OP推进；初始化受ESI/XML、DC、PDO、CoE和用户配置影响。
- 伺服应用：逐从站等待并验证状态转换，不能用固定短延时假设设备已就绪；对不同设备记录初始化依赖和超时。
- 边界：这是Beckhoff工程说明，不应直接推广为所有厂商设备的完整时序；以具体从站手册和ESI为准。
- 归档说明：保存摘要与官方链接，不复制手册全文。
