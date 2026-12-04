# Google Benchmark：User Guide 与重复基准测试

- 来源：https://github.com/google/benchmark/blob/main/docs/user_guide.md
- 访问日期：2026-12-04
- 核验要点：支持预热时间、重复运行、随机交错执行、JSON 输出、运行上下文、均值/中位数/标准差/变异系数和自定义统计。
- 本项目应用：借鉴微基准测试中重复测量、交错顺序、保存运行上下文和机器可读结果的工程做法。
- 适用边界：Google Benchmark 是通用软件基准测试工具；其运行统计不等于伺服逐周期实时性验证，不能替代 deadline miss、WKC、DC 和多轴数据采集。
