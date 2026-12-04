# OMPL PathSimplifier：Shortcutting 与路径简化

- 来源：OMPL 官方 API 与源码
- API：https://ompl.kavrakilab.org/classompl_1_1geometric_1_1PathSimplifier.html
- 源码：https://github.com/ompl/ompl/blob/main/src/ompl/geometric/PathSimplifier.h
- 获取日期：2026-12-04

## 核验摘要

OMPL PathSimplifier 提供 reduceVertices、partialShortcutPath、ropeShortcutPath 等路径简化操作。它们尝试连接路径中非相邻状态，连接成功且路径仍有效时移除中间绕行部分。部分算法在路径段中间采样新连接点。官方说明特别指出，某些操作只是缩短路径，不一定使路径更平滑。

## 工程边界

Shortcutting 不是曲率连续性、速度/加速度/jerk 连续性证明。连接器和状态有效性检测必须与机器人运动学约束相匹配；修改后的路径必须重新执行完整碰撞检查。软件 API 随版本变化，工程项目应锁定 OMPL 版本。
