# Clang Static Analyzer 官方资料摘要

- 官方文档：https://clang.llvm.org/docs/ClangStaticAnalyzer.html
- 官方介绍：https://clang.llvm.org/analyzer/
- 核验日期：2026-12-05
- 能力：分析 C/C++/Objective-C 程序；采用路径敏感、跨过程符号执行；提供 checker、scan-build、配置和跨翻译单元分析等资料。
- 局限：检查能力取决于已实现 checker 和建模；可能误报或漏报；分析运行成本可能高于普通编译。
- 工程用途：伺服控制代码空指针、资源管理、路径相关缺陷等静态检查。
