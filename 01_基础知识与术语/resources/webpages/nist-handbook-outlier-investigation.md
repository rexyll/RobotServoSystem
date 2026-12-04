# NIST/SEMATECH：Outlier Investigation 与探索性数据分析

- 来源：NIST/SEMATECH Engineering Statistics Handbook, Exploratory Data Analysis
- URL：https://www.itl.nist.gov/div898/handbook/eda/eda.htm
- 相关技术：https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h.htm
- 访问日期：2026-12-04
- 核验内容：异常点应结合 run-sequence、lag、直方图、概率图等手段调查。离群样本可能来自采集错误，也可能是有效过程现象；不能只凭统计阈值决定删除。
- 本项目应用：将真实系统长尾、测量链失效、数据处理错误和合法启动/故障工况分开分类；原始样本保留，任何排除必须有预先规则和审计记录。
- 边界：EDA 是调查与建模辅助方法，不提供机器人伺服系统的验收阈值。
- 版权说明：仅保存元数据与摘要。
