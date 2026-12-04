# NASA KSC — Availability Types and Downtime Boundaries

- 官方 PDF：https://extapps.ksc.nasa.gov/Reliability/Documents/Availability_What_is_it.pdf
- 访问日期：2026-12-04
- 核验要点：区分固有可用性 Ai、达成可用性 Aa、运行可用性 Ao 和实测 uptime/required time；各类型对纠正性维护、预防性维护、物流/行政延迟的纳入规则不同。
- 公式提示：Ai 常见简化表达 MTBF/(MTBF+MTTR)；运行可用性可按 uptime/(uptime+downtime) 统计。必须保留来源模型的定义、时间基准和假设，不能只复制公式。
- 本项目应用：为机器人伺服系统区分设计可用性、维护组织能力和实际生产保障可用性。
- 适用边界：该 PDF 是 NASA 公开工程说明；用于解释比较，不替代 IEC 61703 的正式数学定义。
