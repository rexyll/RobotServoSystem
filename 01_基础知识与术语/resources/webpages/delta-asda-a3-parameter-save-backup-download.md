# Delta ASDA-A3：参数保存、备份和下载流程

- 官方资料：https://filecenter.deltaww.com/Products/download/06/060201/Manual/DELTA_IA-ASD_ASDA-A3_UM_EN_20230323.pdf；https://filecenter.deltaww.com/Products/download/06/060201/Software/DELTA_IA-ASD_ASDA-Soft_UM_EN_20140710.pdf
- 版本：ASDA-A3用户手册2023-03-23版；ASDA-Soft用户指南2014-07-10版；访问日期：2026-12-05。
- 核心内容：A3用户手册描述通过面板SET保存参数，并区分只读/写保护、输入越界、Servo On时不可写和需要断电重启生效等状态。ASDA-Soft指南描述保存参数文件、从伺服读取当前参数、编辑参数并下载至伺服，以及下载后重新上电的要求。
- 伺服系统映射：配置工具应支持从设备上传、离线编辑、差异比较、下载、保存确认、必要的重新上电提示和下载后回读验证；参数文件应记录驱动器型号、固件版本和控制模式。
- 边界：不同A3子系列、固件和参数可能存在差异；本摘要只概述手册明确说明的产品行为。下载参数可能改变控制模式、I/O映射和安全相关行为，操作前必须停止运动并按产品手册和设备安全程序执行。
- 核验等级：E1（Delta官方产品手册）。
