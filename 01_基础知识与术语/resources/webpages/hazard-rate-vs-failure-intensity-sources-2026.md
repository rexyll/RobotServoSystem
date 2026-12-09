# Hazard rate、ROCOF与IEC failure intensity来源摘要（56.194）

> 获取日期：2026-12-09；仅保留公开官方链接及摘要，不复制标准全文。

## SRC-01-0232 — NIST/SEMATECH Engineering Statistics Handbook, Chapter 8
- 8.1.2.1 repairable/non-repairable boundary：https://www.itl.nist.gov/div898/handbook/apr/section1/apr121.htm
- 8.1.2.3 failure/hazard rate：https://www.itl.nist.gov/div898/handbook/apr/section1/apr123.htm
- 8.1.2.5 repair rate/ROCOF：https://www.itl.nist.gov/div898/handbook/apr/section1/apr125.htm
- 8.1.7.1 HPP：https://www.itl.nist.gov/div898/handbook/apr/section1/apr171.htm
NIST区分不可修复总体首次失效和可修复系统重复事件；h(t)=f(t)/R(t)=-d ln R(t)/dt；ROCOF m(t)=M'(t)，M(t)为期望累计失效事件数。HPP的恒定发生率依赖模型假设。NIST使用repair rate指ROCOF，不表示维修耗时。

## SRC-01-0230 — IEC 61124:2023
官方目录：https://webstore.iec.ch/en/publication/65838。Edition 4.0，2023-02-24发布。目录分别列failure rate、failure intensity、MTTF和MTBF为符合性试验指标；不能替代规范全文定义。

## SRC-01-1007 — IEC 61703:2016
官方目录：https://webstore.iec.ch/en/publication/25646。Edition 2.0，2016-08-12发布。为IEC 60050-192选定度量提供数学表达式，区分individual item与multi-item system，并提及conditional failure intensity（Vesely failure rate）。本轮仅核对目录范围，不推断IEC failure intensity与NIST ROCOF等同。

## 用词建议
首次失效后退出总体：寿命分布/hazard rate；维修后继续运行并重复计数：ROCOF/维修策略模型；IEC failure intensity/conditional failure intensity：注明版本、条款、对象类别和条件假设。
