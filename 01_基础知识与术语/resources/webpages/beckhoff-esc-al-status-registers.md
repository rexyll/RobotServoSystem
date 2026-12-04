# Beckhoff ESC Register Description：AL 状态寄存器

- 来源 ID：SRC-01-0171
- 官方资料：https://download.beckhoff.com/download/Document/io/ethercat-development-products/ethercat_esc_datasheet_sec2_registers_v3.3.pdf
- 访问日期：2026-12-04

## 本项目核验摘录

- AL Control：0x0120–0x0121，主站请求状态。
- AL Status：0x0130–0x0131，从站实际状态；低四位表示 INIT/PREOP/BOOT/SAFEOP/OP，bit 4 表示错误，bit 6 表示警告。
- AL Status Code：0x0134–0x0135，报告状态转换错误/警告代码。

## 工程边界

保留寄存器原始值与状态转换前后快照。AL Status Code 应结合设备手册、ESC 版本和固件解释，不能仅凭通用错误码摘要断言根因。
