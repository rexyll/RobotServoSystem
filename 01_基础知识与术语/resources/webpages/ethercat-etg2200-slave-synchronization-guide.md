# EtherCAT Technology Group ETG.2200 — Slave Implementation Guide

- 发布者：EtherCAT Technology Group
- 文档：ETG.2200 EtherCAT, EtherCAT P and Safety over EtherCAT Slave Implementation Guide
- 官方 PDF：https://www.ethercat.org/download/documents/ETG2200_V3i2i0_G_R_SlaveImplementationGuide.pdf
- 获取日期：2026-12-04
- 核验等级：E2（协议组织公开技术指南）
- 归档：官方链接与摘要，不复制全文。

## 核验要点
- 指南区分 FreeRun、由 SyncManager 事件触发以及 Distributed Clocks 的 SYNC0/SYNC1 事件同步。
- DC 从站具备本地时钟并可提供高精度时间戳；从站本地应用的实际触发仍需结合 ESC 事件、固件中断和应用任务实现。
- 网络时钟同步不等于所有应用层任务、ADC 采样或 PWM 更新天然同步。

## 用途
支撑第 51 节时钟同步、事件同步、通信同步和应用层同步的分层定义。
