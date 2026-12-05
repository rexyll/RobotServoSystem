# ETG.2200 EtherCAT Slave Implementation Guide — 状态机摘要

- 原始资料：https://www.ethercat.org/download/documents/ETG2200_V3i1i0_G_R_SlaveImplementationGuide.pdf
- 来源ID：SRC-01-0513；版本V3.1.0；访问日期：2026-12-05。
- 核心内容：INIT、PREOP、SAFEOP、OP及可选BOOT状态具有不同通信能力；PREOP支持邮箱但无过程数据交换；SAFEOP可更新输入且输出保持预定义状态；OP允许有效过程数据输入输出。
- 伺服应用：启动流程应分别验证从站状态、邮箱初始化、PDO映射、过程数据和输出有效性。
- 边界：SAFEOP的输出语义不等同于经认证的安全功能或STO；具体行为须核对设备实现。
- 归档说明：保存摘要与原始链接，不保存或转载受版权保护的指南全文。
