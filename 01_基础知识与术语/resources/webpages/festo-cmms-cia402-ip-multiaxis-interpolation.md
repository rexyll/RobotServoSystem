# Festo CMMS：CiA 402 Interpolated Position Mode 多轴同步示例

- 来源 ID：SRC-01-0177
- 官方手册：https://media.festo.com/assets/attachment-files/322433731ee118f501d3633f43a094abcd10c681618d6beb81eed0909ca9de7c81ca611e5b2f2d73a6b0ce541b32436764782601aff3043d9cad8a3fcfd3eb12/CMMS_D-C-CO-EN-1404NH-8034536.pdf
- 手册编号：GDCP-CMMS/D-C-CO-EN, 1404NH, 2014-04
- 访问日期：2026-12-04
- 相关章节：6.4，pp. 121–126；对象 0x60C1、0x60C2

## 核验摘录

- IP 模式支持多轴应用中的同步位置给定；上位控制器按固定同步间隔发送 SYNC 与位置目标。
- 该手册所述产品在两个位置点之间由驱动器独立插补；手册示例内部位置控制周期为 400 μs，推荐同步间隔取其整数倍。
- 0x60C1 为插补数据记录；0x60C2 配置插补时间周期及单位/指数；手册说明同步周期必须保持准确。

## 工程边界

400 μs、6.4 ms 等数值仅为该产品系列的手册示例，不能作为 CiA 402/IP 通用周期要求。其他驱动器的缓冲、插补算法和周期限制可能不同。
