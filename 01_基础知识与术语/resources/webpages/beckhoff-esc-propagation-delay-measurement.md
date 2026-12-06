# EtherCAT DC传播延迟测量与补偿（资料摘要）

- 来源：Beckhoff, *EtherCAT Slave Controller Hardware Data Sheet, Section I – Technology*, Version 2.5, 2025-07-28，§§9.1.1–9.1.2，I-62～I-66。
- 原始资料：https://download.beckhoff.com/download/document/io/ethercat-development-products/ethercat_esc_datasheet_sec1_technology_v2.5.pdf
- 获取/核验日期：2026-12-06
- 仓库来源ID：SRC-01-0563（与SYNC0/SYNC1使用同一份手册，不另建重复来源ID）。
- 保存策略：该手册保留官方链接和必要技术摘要；未复制受版权保护的PDF原文。

## 1. 传播延迟的组成

DC传播延迟是参考时钟到某一从站本地时钟之间的拓扑路径延迟。它包括沿路径各ESC/PHY的处理/转发延迟，以及ESC之间电缆的传播延迟。不能把它简化成纯电缆长度乘传播速度，也不能与Linux主站线程调度延迟或整个应用的端到端响应时间混为一谈。

## 2. §9.1.2所述测量流程（Beckhoff ESC示例）

1. 主站向DC Receive Time Port 0寄存器发起广播写入（至少首字节）。
2. 从站ESC在本地时间域内记录测量帧以太网前导码首位到达各端口的时刻，保存到Receive Time Port 0～3等寄存器。
3. 主站读取各端口时间戳，结合已知的网络拓扑、各ESC处理/转发延迟和线缆传播延迟计算参考时钟到各从站的路径延迟。
4. 将每个从站相对于参考时钟的delay写入System Time Delay寄存器0x0928:0x092B。

寄存器摘要：
- 0x0900:0x0903：Receive Time Port 0
- 0x0904:0x0907：Receive Time Port 1
- 0x0908:0x090B：Receive Time Port 2
- 0x090C:0x090F：Receive Time Port 3
- 0x0918:0x091F：Receive Time ECAT processing unit
- 0x0928:0x092B：System Time Delay（参考时钟至该ESC的延迟）
- 0x0920:0x0927：System Time Offset（System Time与本地时间的差），它不是传播延迟寄存器
- 0x0936：Receive Time Latch Mode，手册注明为ET1200特定寄存器。

## 3. 时间戳计算中的关键陷阱

- 测量传播延迟不要求各DC时钟先完成同步；测量过程使用各ESC本地时间。
- 不同从站的本地时间可能尚未同步，因此不同从站间的原始Receive Time时间戳没有直接可比性。应使用同一个ESC内部不同端口接收时间之间的差值，并结合拓扑与ESC特定参数计算。
- 手册对部分两端口设备允许不实现DC，相关延迟可在相邻DC-capable设备之间作为附加wire delay处理；多端口设备的能力要求与具体ESC实现有关。
- 手册指出，部分ESC用对Port 0广播写入作为锁存其他端口下一帧时间戳的触发条件；对这种实现，如果环网上仍有其他帧在途，时间戳可能不对应同一测量帧，需按手册要求保证测量时机/网络状态。
- ET1200的0x0936接收时间锁存模式和反向/转发方向测量限制是特定型号实现；ESC20等其他产品限制也须按型号资料确认。

## 4. 三种不同的时钟校正量

- **Propagation delay**：参考时钟至从站的网络拓扑路径延迟。
- **System Time Offset**：从站本地时钟与System Time之间的时间偏差；Beckhoff寄存器0x0920:0x0927。
- **Drift compensation**：运行期处理参考时钟与从站本地时钟的频率差/长期漂移。手册将其与传播延迟测量、初始offset compensation分开描述。

IgH主站的参考时钟同步/从站时钟同步API属于应用侧系统时间同步实现，不是上述ESC端口物理路径测量算法的替代品。

## 5. 型号与配置边界

Beckhoff说明Section I/II是系列通用章节，可能描述特定ESC型号并不支持的寄存器或功能；须查目标ESC的Section III、寄存器概览、ESI及芯片/模块修订版。路径拓扑、端口方向、冗余环网、线缆、ESC/PHY种类与主站实现都会影响计算和可用性。最终数值必须在目标设备组合上按制造商规定验证。

## 6. 与知识库术语映射

- RBS-TERM-0958：传播延迟补偿（活动主条目）。
- RBS-TERM-1037：重复历史ID，映射至0958。
- RBS-TERM-0148：Distributed Clocks时钟体系。
- RBS-TERM-0957：被选定的DC参考时钟实体。
- RBS-TERM-0261：建立和维持DC时钟对齐的同步过程。

本摘要是对公开厂商资料的技术归纳，不代表目标设备已完成寄存器在线读写、传播延迟实测、HIL或机器人实机验收。
