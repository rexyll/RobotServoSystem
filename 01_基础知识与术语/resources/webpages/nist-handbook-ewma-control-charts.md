# NIST/SEMATECH：EWMA Control Charts

- 来源：NIST/SEMATECH Engineering Statistics Handbook, 6.3.1.4。
- URL：https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc314.htm
- 访问日期：2026-12-04
- 核验要点：EWMA 递归统计量结合当前观测与历史统计量；权重参数决定历史影响衰减；适合检测较小或渐进的均值变化。
- 典型表达：z_t = λx_t + (1-λ)z_(t-1)。控制限依赖基线均值/方差、分组和设计参数。
- 本项目应用：监测 execution time、deadline slack、DC deviation、command age 等的缓慢漂移。
- 适用边界：不能平滑掉单次硬 deadline miss；NIST 示例参数不是伺服系统通用推荐值。
