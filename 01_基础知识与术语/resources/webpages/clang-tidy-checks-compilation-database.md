# clang-tidy：C++ 静态检查与编译数据库

- 官方资料：https://clang.llvm.org/extra/clang-tidy/
- 来源：SRC-01-0440
- 版本：LLVM/Clang Extra Clang Tools 在线文档；访问日期：2026-12-05
- 核心内容：clang-tidy 提供可配置检查组，包含 bugprone、性能、可读性、现代化和 clang-analyzer 检查；建议使用 compile_commands.json 还原实际编译参数。
- 伺服应用：在CMake工程中导出编译数据库，对C++驱动、控制算法和中间件执行增量及全量检查；按项目规则启用检查组并审查自动修复。
- 限制：检查结果受编译参数、头文件过滤、检查集和工具版本影响；仅对diff行过滤可能遗漏由改动引发但报告位置在其他行的问题，重要版本应做全量或受影响文件分析。