# TI AM243x：EtherCAT从站CiA 402示例资料摘要

- 官方资料：Texas Instruments AM243x Industrial Communications SDK，EtherCAT Slave: CiA 402 Example
- SDK版本：09.02.00.09
- 原始链接：https://software-dl.ti.com/processor-industrial-sw/esd/motor_control_sdk/am243x/09_02_00_09/ind_comms_sdk/docs/am243x/ethercat_slave/example2.html
- 访问日期：2026-12-05
- 对应来源：SRC-01-0494

## 核对要点
- 示例展示三轴电机控制应用，涉及CSP、CSV和CST。
- 文档明确CiA 402 FSA独立于EtherCAT State Machine；前者描述驱动应用行为和驱动器可接受的命令，后者管理EtherCAT通信状态。
- 状态由主站控制字请求，也可能由驱动器内部事件改变；当前状态通过状态字反馈。
- 0x6040为Controlword，0x6041为Statusword；示例列出0x0006 Shutdown、0x0007 Switch On、0x000F Enable Operation、0x0000 Disable Voltage、0x0002 Quick Stop、0x0080 Fault Reset。
- 示例列出状态字常见模式值，并列出0x6060/0x6061模式请求/显示以及位置、速度、转矩目标/反馈对象。
- TI示例将状态机实现与运动控制应用分层，并允许注册外部状态机实现。

## 使用边界
这是特定SDK版本的从站示例，不构成所有驱动器的规范性定义。示例中的对象支持、模式、状态值和实现方式必须结合设备及协议版本核对。示例代码和页面不是对CiA规范全文的替代。
