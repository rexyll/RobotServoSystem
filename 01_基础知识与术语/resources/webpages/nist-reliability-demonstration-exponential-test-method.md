# NIST/SEMATECH — Exponential life distribution (HPP model) tests

- 页面：https://www.itl.nist.gov/div898/handbook/apr/section3/apr311.htm
- 章节：Engineering Statistics Handbook, 8.3.1.1
- 访问日期：2026-12-04
- 对应来源：SRC-01-0232（复用既有 Chapter 8 来源登记）

## 方法摘要
NIST 说明指数寿命/HPP 模型常用于 MTBF 符合性试验，前提是失效率恒定。试验计划可预先规定允许失效数和置信度，并据此确定所需累计试验时长。零失效、90% 置信度的时间因子约为 2.30 倍目标 MTBF；允许失效数增加时，试验时间相应增加。

## 伺服系统工程映射
对同一配置、可比任务剖面且独立的多个样品，可汇总有效运行暴露量。记录轴小时、负载、任务剖面、样品身份和失效事件；样品异质、共享应力或恒定失效率假设不成立时，不得简单汇总。

## 使用边界
指数模型不适用于所有磨损/老化寿命。该页面是统计方法参考，不是伺服产品可靠性标准，也不替代正式试验计划和风险分配。
