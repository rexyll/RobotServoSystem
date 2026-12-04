# NIST Weibull/对数正态可靠性试验规划

- 来源：NIST/SEMATECH Engineering Statistics Handbook, 8.3.1.2 与 8.1.6.2
- 官方页面：https://www.itl.nist.gov/div898/handbook/apr/section3/apr312.htm
- Weibull 分布公式：https://www.itl.nist.gov/div898/handbook/apr/section1/apr162.htm
- 访问日期：2026-12-04

## 可支持的内容
NIST 指出，Weibull 和对数正态模型通常具有两个参数，试验计划依赖形状参数、尺度参数、删失方式及预期失效信息。若形状参数有可靠先验依据，可据此构造计划；若参数需从试验数据估计，则应评估失效数量和失效时间分布，并可通过仿真比较候选计划的估计表现。

Weibull 可靠度为 R(t)=exp[-(t/eta)^beta]，形状参数 beta 决定危险率随时间的趋势。beta=1 时退化为指数模型；beta 不等于 1 时，不应把指数零失效公式直接作为 Weibull 置信界。

## 使用限制
少量失效、严重删失或单一应力水平可能无法稳定估计形状参数。不能只依据某个模型拟合优度就作远距离寿命外推；应结合失效机理、参数不确定性、删失和应力模型进行验证。

## 对本知识库的映射
支持第 56.46 节非指数模型的样本量设计、参数假设、删失处理和仿真敏感性分析。