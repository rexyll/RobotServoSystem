# ETG.2200 V3.2.2：ESM、FMMU、SyncManager 与 DC

- 来源 ID：SRC-01-0169
- 发布组织：EtherCAT Technology Group
- 文档：ETG.2200 EtherCAT Implementation Guide, V3.2.2
- 日期：2025-05-21
- 官方资料：https://www.ethercat.org.cn/download/documents/ETG2200_V3i2i2_G_R_EtherCATImplementationGuide.pdf
- 访问日期：2026-12-04

## 本项目核验摘录

- ESM 状态包含 INIT、PREOP、SAFEOP、OP，BOOT 为可选状态。
- PREOP 提供 mailbox 通信，不提供 PDO 周期过程数据通信；SAFEOP 可更新输入而输出保持安全状态；OP 提供正常输入/输出过程数据交换。
- INIT→PREOP 配置 mailbox SM，并可初始化 DC；PREOP→SAFEOP 配置 PDO、过程数据 SM、FMMU 和 DC；SAFEOP→OP 前主站应发送有效输出数据。
- FMMU 将主站逻辑过程映像映射到从站物理本地地址；SyncManager 管理 ESC DPRAM 与本地 PDI 对同一数据缓冲区的访问一致性。
- SM mailbox 模式采用握手机制，适用于非周期应用层参数通信；buffered 模式常用于周期数据。
- DC 同步 ESC 本地时钟；CoE 属于 mailbox 应用层协议，PDO 承载周期过程数据。

## 工程边界

本摘要是对官方资料的事实核对和项目化解释，不复制标准/受版权保护文档全文。SM 编号、PDO 方向和 DC 配置应核对具体设备 ESI/手册。
