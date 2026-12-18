# Servo feedback freshness and clock-domain source notes (56.438)

研究日期：2026-12-19。下列官方资料说明具体平台/产品语义，不构成通用伺服同步保证。

## SRC-01-1266 — Linux man-pages: clock_gettime(3)
- URL: https://man7.org/linux/man-pages/man3/clock_gettime.3.html
- 官方 Linux man-pages 项目在线手册；访问日期：2026-12-19。
- 要点：CLOCK_REALTIME 是可设置的系统墙上时钟；CLOCK_MONOTONIC 不受系统时间离散跳变影响；CLOCK_BOOTTIME 在单调时钟基础上计入系统 suspend 时间。
- 用途：区分日志/民用时间与本机经过时间；说明重启、休眠语义需纳入 epoch 和所选时钟设计。
- 限制：不同操作系统、内核、容器与设备可能提供不同 clock id 和语义；应用需核验部署平台。

## SRC-01-1267 — Beckhoff: EtherCAT Distributed Clocks — default settings
- URL: https://infosys.beckhoff.com/content/1033/ethercatsystem/2469102219.html
- 厂商官方在线文档；访问日期：2026-12-19。
- 要点：支持 DC 的 ESC 具备本地硬件时钟；EtherCAT 主站使用一个 reference clock 对其他支持 DC 的时钟进行同步；文档说明设备同步精度与时钟能力。
- 用途：说明 EtherCAT DC 的多设备时钟同步和能力协商背景。
- 限制：仅适用于具备相应 DC 能力的设备和兼容主站，不能推广为所有从站功能。

## SRC-01-1268 — Beckhoff: EtherCAT Distributed Clocks — principle and clock range
- URL: https://infosys.beckhoff.com/content/1033/ethercatsystem/2469118347.html
- 厂商官方在线文档；访问日期：2026-12-19。
- 要点：DC 设备时钟以 reference clock 为基准同步；部分设备使用 32-bit 计数器，低位时钟以纳秒单位约 4.2 秒回绕；另有 64-bit 设备。
- 用途：支撑 DC timestamp 位宽需按具体 ESC 文档核实，以及 32-bit 回绕/epoch 处理。
- 限制：不是 EtherCAT 全部设备的统一位宽规定；数字描述仅作对应 Beckhoff 文档示例。

## SRC-01-1269 — ros2_control Humble: hardware_interface::SystemInterface
- URL: https://control.ros.org/humble/doc/api/classhardware__interface_1_1SystemInterface.html
- ROS 2 Control 官方 API 文档；访问日期：2026-12-19。
- 要点：SystemInterface::read(time, period) 接收控制周期开始时间和上一个周期测量耗时；硬件读取结果需更新导出的 state interfaces。
- 用途：区分控制周期时间参数与设备实际采样时间；驱动需要明确自身反馈时间戳语义。
- 限制：此 API 文档不是所有 ros2_control 插件的采样时间戳保证，也不是硬实时延迟证明。

## SRC-01-1270 — LinuxPTP: ptp4l(8)
- URL: https://www.linuxptp.org/documentation/ptp4l/
- LinuxPTP 官方文档；访问日期：2026-12-19。
- 要点：ptp4l 支持硬件/软件时间戳及 PTP 时钟同步配置；具体网络传输、时间戳方式与时钟行为受配置影响。
- 用途：说明 PTP 同步状态与硬件时间戳能力必须检查，不能把“启用了 PTP”简化为零误差。
- 限制：配置和设备支持决定精度；文档参数默认值不是机器验收标准。

## SRC-01-1271 — LinuxPTP: phc2sys(8)
- URL: https://www.linuxptp.org/documentation/phc2sys/
- LinuxPTP 官方文档；访问日期：2026-12-19。
- 要点：phc2sys 用于在 PTP Hardware Clock 与系统时钟之间同步；PTP time scale 与 UTC time scale 可能不同，PHC 与系统时钟承担不同时间角色。
- 用途：支撑 PHC / CLOCK_REALTIME / 其他设备时钟需要显式映射和偏移维护。
- 限制：不保证某个机器人实际网卡、PHC、EtherCAT DC 和控制器时钟已同步。

## 总体证据边界
- PTP、EtherCAT DC 与 Linux clock API 是不同层次的时钟机制，不能把它们的原始整数时间戳直接比较。
- 时钟 offset 与 uncertainty 必须来自部署中的受控测量/协议状态；本专题测试使用人工构造数据，不测量真实同步精度。
- 时间戳只能辅助判定样本时效；必须结合 source identity、sample quality、sequence、epoch 与设备状态。
- 本归档只保存摘要与官方链接，不复制标准或手册全文。
