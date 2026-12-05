# Clang Sanitizers：运行时缺陷检测

- 官方资料：
  - AddressSanitizer：https://clang.llvm.org/docs/AddressSanitizer.html
  - UndefinedBehaviorSanitizer：https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html
  - ThreadSanitizer：https://clang.llvm.org/docs/ThreadSanitizer.html
  - LeakSanitizer：https://clang.llvm.org/docs/LeakSanitizer.html
- 来源：SRC-01-0443
- 版本：LLVM/Clang 在线文档；访问日期：2026-12-05
- 核心内容：ASan 检测多类内存越界和释放后使用；UBSan检测所选未定义行为；TSan检测数据竞争；LSan检测内存泄漏。检测依赖插桩构建和实际执行路径。
- 伺服应用：对控制器非实时进程、配置解析、通信服务、日志、诊断和测试工具运行 sanitizer；将检测结果与具体构建和测试集绑定。
- 限制：插桩改变运行时开销、内存布局和时序；TSan典型开销显著，且要求尽可能完整插桩；Sanitizer不适合作为硬实时性能/抖动测量构建，也不能替代HIL/实机验证。LSan运行时并非为安全敏感生产可执行文件设计。