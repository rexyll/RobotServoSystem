# Cppcheck：静态分析与 MISRA Addon 限制

- 官方资料：https://cppcheck.sourceforge.io/manual.html
- 来源：SRC-01-0442
- 版本：在线手册；访问日期：2026-12-05
- 核心内容：Cppcheck 提供 C/C++ 静态分析和 addon 机制；MISRA addon 可依据外部规则文本检查，但开源版只部分覆盖 MISRA 规则，完整覆盖能力与商业版本有关。
- 伺服应用：作为与Clang工具链互补的分析器，检查资源管理、错误处理、可疑表达式和部分嵌入式编码规则。
- 限制：使用 addon 不等于完整MISRA合规；规则文本许可、版本、适用语言、工具版本和未实现规则都需核实。不得把“工具运行成功”写成“符合MISRA”。