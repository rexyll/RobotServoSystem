# Sundaram 等（2022）：任务专用 capability map

- 来源 ID：SRC-01-0140
- 论文：Task-specific robot base pose optimization for robot-assisted surgeries
- 作者：Ashok M. Sundaram、Nikola Budjakoski、Julian Klodmann、Máximo A. Roa
- 期刊：Frontiers in Robotics and AI, 9, 899646 (2022)
- DOI：https://doi.org/10.3389/frobt.2022.899646
- 开放全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC9755868/
- 获取日期：2026-12-04

## 核心核验摘要

1. 论文以 TCP 位置体素为基础，并为每个位置关联离散姿态集合。
2. capability/reachability index 表示一个位置体素内可实现姿态数与测试姿态总数之比。
3. 论文将全局机器人 capability map 适配到具体手术任务、入口点和远程中心约束，形成任务专用地图。
4. 地图可用于预先选择机器人基座位置，也可在手术设置阶段辅助判断目标任务位姿是否可达。
5. 论文指出碰撞避免和禁止区域可以作为地图进一步扩展的约束；因此不能假定所有 capability map 已经自动纳入完整碰撞检测。

## 使用边界

- 研究场景是机器人辅助手术，含特定工具/入口点约束，不能直接等同于一般工业机器人能力地图。
- 姿态覆盖率依赖离散姿态集合，不等同于连续 SO(3) 的严格全姿态可达证明。
- 地图只能证明其计算模型和约束范围内的结果，不能替代实际系统安全验证。

## 归档说明

论文为开放获取，仍仅保存摘要和元数据链接，不复制全文。
