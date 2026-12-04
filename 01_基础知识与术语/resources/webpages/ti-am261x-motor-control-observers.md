# TI AM261x Motor Control SDK — Observer algorithms

- 来源：Texas Instruments, AM261x Motor Control SDK
- 官方链接：https://software-dl.ti.com/processor-industrial-sw/esd/motor_control_sdk/am261x/latest/docs/api_guide_am261x/OBSERVERS.html
- 获取日期：2026-12-04
- 对应来源编号：SRC-01-0078

## 工程摘要

文档分别列出 eQEP 编码器角度计算、Hall 速度/角度、Enhanced Sliding Mode Observer（eSMO）转子角度估计，以及 speedcalc/speedfr 速度测量算法。该分类有助于区分传感式位置反馈、无传感器转子角度估计和速度计算模块。

## 使用边界

SDK 支持项、算法实现和 API 均与器件及 SDK 版本绑定。不能将 eSMO 等同于所有滑模观测器，也不能把该 SDK 的模块结构视为跨厂商标准。
