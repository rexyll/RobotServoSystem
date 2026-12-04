# NIST/SEMATECH：CUSUM Control Charts

- 来源：NIST/SEMATECH Engineering Statistics Handbook, 6.3.2.3。
- URL：https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc323.htm
- 访问日期：2026-12-04
- 核验要点：CUSUM 对观测相对目标值的偏差进行累积；对较小且持续的均值偏移可比只看单点的 Shewhart 方法更敏感；tabular CUSUM 使用参考值 k 和决策阈值 h。
- 本项目应用：检测实时任务延迟、CPU 余量或轴间时间偏差持续朝不利方向变化。
- 适用边界：k/h 必须按目标漂移、误报/漏报代价和数据特性设计；统计信号不等于硬故障或安全动作。
