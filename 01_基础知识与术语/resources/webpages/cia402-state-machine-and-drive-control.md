# CiA 402驱动器状态机与EtherCAT过程数据资料摘要

## 来源
- SRC-01-0588：Texas Instruments, *EtherCAT Slave: CiA 402 Example*，https://software-dl.ti.com/processor-industrial-sw/esd/motor_control_sdk/am243x/09_02_00_09/ind_comms_sdk/docs/am243x/ethercat_slave/example2.html
- SRC-01-0589：ABB Motion, *Controlling ACS drives over EtherCAT via CiA402 profile*, AN00256，https://library.e.abb.com/public/52b4831c464449edb14e2bf4a909d266/AN00256-ACS_drives_over_EtherCAT_via_CiA402_Rev_A_EN.pdf

## 核心内容
TI示例说明0x6040 Controlword请求CiA 402状态转换，0x6041 Statusword反馈驱动器状态，并列出Shutdown、Switch On、Enable Operation、Disable Voltage、Quick Stop、Fault Reset等控制命令示例及相应状态字模式。ABB应用说明展示CiA 402驱动器状态机各状态、转换及Quick Stop/Fault Reaction Active含义，指出Fault Reaction Active和Quick Stop Active期间可能仍执行停止过程，不能把状态转换当作机械静止证明。

## 工程边界
- 控制字命令值仅是常见配置/示例，需核对CiA 402规范版本和驱动器手册，不能不加验证地跨厂商复制。
- 状态字需按状态掩码、厂商位和模式相关位解释。
- Operation Enabled不证明反馈新鲜；Quick Stop Active不证明轴已停止。
- Fault Reaction Active期间不应与驱动器内部故障反应竞争发送冲突命令。

## 适用范围
用于56.108驱动器状态机与反馈质量正交关系、普通控制状态转换及故障响应边界。并非安全功能认证资料。
