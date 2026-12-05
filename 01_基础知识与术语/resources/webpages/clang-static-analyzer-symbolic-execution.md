# Clang Static Analyzer：路径敏感静态分析

- 官方资料：https://clang.llvm.org/docs/ClangStaticAnalyzer.html
- 来源：SRC-01-0439
- 版本：LLVM/Clang 在线文档；访问日期：2026-12-05
- 核心内容：Clang Static Analyzer 面向 C、C++ 和 Objective-C，采用路径敏感、跨过程符号执行；提供 scan-build、CodeChecker 等使用入口，并说明 checker、跨翻译单元分析、污点分析和误报处理。
- 伺服应用：检查控制状态机、参数解析、错误处理、资源生命周期、通信数据处理中的空指针、错误路径和部分资源管理缺陷。
- 限制：分析受模型、路径状态、依赖源码可见性和 checker 能力限制；没有告警不能证明无缺陷。