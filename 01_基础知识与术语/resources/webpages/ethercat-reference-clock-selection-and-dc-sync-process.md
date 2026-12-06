# EtherCAT DC参考时钟选择与同步过程

- ETG.2200 V3.2.3（2026-03-06）：https://www.ethercat.org/download/documents/ETG2200_V3i2i3_G_R_EtherCATImplementationGuide.pdf
- ETG EtherCAT Device Protocol Poster：https://www.ethercat.org/download/documents/EtherCAT_Device_Protocol_Poster.pdf
- Beckhoff EtherCAT Distributed Clocks：https://infosys.beckhoff.com/content/1033/ethercatsystem/2469118347.html
- Beckhoff Requirement 1: local synchronization：https://infosys.beckhoff.com/content/1033/el6685/2481002251.html
- Beckhoff ESC Technology v2.5：https://download.beckhoff.com/download/Document/io/ethercat-development-products/ethercat_esc_datasheet_sec1_technology_v2.5.pdf
- IgH EtherCAT Master 1.6 API：https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
- 来源ID：SRC-01-0155、SRC-01-0156、SRC-01-0157、SRC-01-0460、SRC-01-0488、SRC-01-0489、SRC-01-0492
- 核验日期：2026-12-06

## 1. 参考时钟（Reference Clock）

在EtherCAT DC网络中，参考时钟是被选定用作本网络其他DC-capable本地时钟同步基准的DC时钟。ETG.2200称通常由第一个启用DC的SubDevice担任；Beckhoff资料也说明一般自动选取拓扑中第一个支持DC的从站。

“通常第一个”不是跨所有产品和配置的绝对规则。具体选取受主站配置、设备的DC能力、拓扑和可能的外部同步/潜在参考时钟配置影响。调试与验收应记录实际选中的从站身份、拓扑位置、ESC能力和主站配置，不应仅凭物理顺序推断。

参考时钟通常位于DC-capable EtherCAT从站ESC内，其本地时钟作为DC System Time基准。主站时钟可能在启动时向其提供初始时间，或按实现与其同步；因此，EtherCAT MainDevice、主机操作系统CLOCK_MONOTONIC/墙上时钟、UTC/NTP/PTP上层时间源不应在术语上直接等同于EtherCAT Reference Clock。

## 2. DC时钟同步过程

DC同步过程是主站建立并持续维持网络各DC本地时钟与参考时钟保持一致的操作过程，概括为：

1. **传播延迟测量**：初始化期间通过ESC端口接收时间戳和网络拓扑信息计算设备间传播延迟，并按从站写入对应延迟补偿值。该过程考虑电缆和ESC/PHY转发延迟。
2. **偏移补偿**：计算各本地时钟相对参考时钟/DC System Time的时间偏移，并校正时钟起始时间差和拓扑传播延迟。
3. **漂移补偿**：本地晶振/PLL存在频率偏差，主站在运行期间周期性读取参考时钟并校正其他DC时钟，抑制随时间积累的相对偏差。
4. **主站时钟耦合（依实现）**：主站本地软件时钟可在初始化时提供初值或跟随DC参考时间运行；与UTC/外部主时钟的同步是更上层的时间域耦合，不应取代短期DC从站同步机制。

Beckhoff ESC技术资料将传播延迟测量、参考时钟偏移补偿、时间控制环复位和漂移补偿分别描述。ETG.2200从站实现指南亦说明传播延迟测量、漂移补偿、偏移补偿及周期性ARMW同步数据报的作用。不同主站和ESC实现的具体初始化次序、周期和寄存器行为，应按相应版本手册核验。

## 3. DC同步与SYNC事件的边界

- **DC System Time同步**：让各DC-capable本地时钟共享共同时间基准。
- **SYNC0/SYNC1**：ESC基于已建立的DC时间在配置时刻产生的同步事件/中断。
- **Latch事件**：由外部信号触发硬件时间戳捕获，与SYNC脉冲的输出/中断功能不同。
- **从站应用同步**：从站应用可以响应SYNC/SM事件，但实际采样、PDO锁存、电流环和PWM时刻取决于设备设计。

因此，“时钟同步过程”不应将“SYNC0/SYNC1事件触发应用采样/输出”直接写成同步本身的定义；前者建立共同时间，后者消费共同时间安排事件。

## 4. 适用边界

- 只有支持DC且由主站正确配置管理的节点参加相应DC同步；并非每台EtherCAT从站都必须支持DC。
- 参考时钟是DC域内部基准，不天然等于UTC或绝对准确的全球时间。
- 上层外部时钟可调整/跟踪参考时钟，但外部时间域与DC时间域仍需要明确映射和误差边界。
- DC时钟同步精度不等于主站实时任务调度延迟、PDO帧一定在锁存窗口前到达、驱动器内部ADC/电流环/PWM同步误差或多轴机械响应误差。
- 不把单一厂商文档中的典型同步精度当成所有设备和系统的通用保证。

## 5. 对机器人伺服工程的检查项

- 记录参考时钟从站Vendor ID、Product Code、Revision、序列号、拓扑位置和DC能力。
- 记录主站选择参考时钟的配置、主站应用版本、ESC型号/修订和设备ESI版本。
- 分开测量各从站相对参考时钟的offset、propagation delay和长期drift。
- 记录DC初始化、拓扑变化、从站掉线/恢复后重新同步的行为。
- 分别测量SYNC0/SYNC1相位、PDO发送/锁存窗口、驱动内部采样和控制输出事件。
- 将DC System Time与Linux单调时钟、墙上时钟和外部PTP/NTP时间的映射及不确定度单独记录。
