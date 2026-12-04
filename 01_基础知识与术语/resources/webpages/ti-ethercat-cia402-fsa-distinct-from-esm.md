# TI EtherCAT Slave API：CiA 402 FSA 与 ESM 的区分

- 来源 ID：SRC-01-0174
- 官方文档：https://software-dl.ti.com/mcu-plus-sdk/esd/AM243X/08_00_00_21/exports/docs/industrial_protocol_docs/am243x/ethercat_slave/group___e_c___a_p_i___s_l_v___ci_a402_gafd4f84fe0069d015bbfd3d9c4fc67644.html
- 访问日期：2026-12-04

## 本项目核验摘录

TI 文档说明 CiA 402 state machine 用于控制 power drive system，并明确其 FSA 与 EtherCAT communication State Machine（ESM）不同。CiA 402 状态包括低层/高层功率状态和 torque-enabled 状态。

## 工程边界

本条仅支持“双状态机不可混为一谈”的架构事实；具体 CiA 402 状态转换、Controlword/Statusword 位定义和选项行为，应查阅适用版本的 CiA 402 规范及驱动器手册。
