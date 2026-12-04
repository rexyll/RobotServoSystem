# NIST/SEMATECH：Autocorrelation Plot

- 来源：NIST/SEMATECH Engineering Statistics Handbook, 1.3.3.1
- URL：https://www.itl.nist.gov/div898/handbook/eda/section3/eda331.htm
- 访问日期：2026-12-04
- 核验内容：自相关图展示不同时间滞后下的相关系数，可用于检查相邻/远距离样本间的时间依赖；NIST 特别指出，自相关只是随机性的一种检验，未发现显著自相关并不证明数据完全随机。
- 本项目应用：对逐周期延迟、release jitter、execution time 和 deadline slack 生成 run-sequence 与 autocorrelation plot；若存在相关性，不直接使用假设独立样本的标准误公式。
- 边界：自相关分析不能证明因果，也不能取代故障 trace 和受控复现实验。
- 版权说明：仅保存元数据与摘要。
