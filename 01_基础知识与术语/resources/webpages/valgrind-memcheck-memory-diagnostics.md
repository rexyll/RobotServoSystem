# Valgrind Memcheck：内存错误与未初始化值检测

- 官方资料：https://valgrind.org/docs/manual/mc-manual.html
- 来源：SRC-01-0444
- 版本：Valgrind User Manual 在线文档；访问日期：2026-12-05
- 核心内容：Memcheck可发现非法读写、使用未初始化值、错误释放、重复释放、分配/释放方式不匹配和内存泄漏；可通过origin tracking辅助定位未初始化值来源。
- 伺服应用：在可运行Valgrind的Linux测试环境中检查配置、诊断、通信和控制器非实时模块的内存生命周期。
- 限制：模拟执行带来显著性能开销，不适用于真实实时性测量；外部硬件寄存器、DMA、驱动和未插桩边界可能限制检测精度。