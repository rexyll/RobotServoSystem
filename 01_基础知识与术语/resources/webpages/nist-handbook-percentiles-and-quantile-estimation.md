# NIST/SEMATECH：Percentiles 与 Quantile Estimation

- 来源：NIST/SEMATECH Engineering Statistics Handbook, 7.2.6.2
- URL：https://www.itl.nist.gov/div898/handbook/prc/section2/prc262.htm
- 访问日期：2026-12-04
- 核验内容：分位数基于次序统计量；样本分位数估计可能使用不同的秩定义和插值方法。NIST 页面讨论 R6、R7、R8 等常见方法，并指出软件实践并非完全统一。
- 本项目应用：报告必须声明 p95/p99/p99.9 的计算方法、样本量、有效样本数和尾部观测数量；版本比较使用同一算法。
- 边界：分位数是样本分布描述，不等于置信区间，也不直接给出未来 deadline miss 概率；高分位数样本不足时应标记估计不稳定。
- 版权说明：仅保存元数据与摘要。
