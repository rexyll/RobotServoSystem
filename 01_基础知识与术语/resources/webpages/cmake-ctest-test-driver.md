# CMake CTest：测试驱动与结果输出

- 官方资料：https://cmake.org/cmake/help/latest/manual/ctest.1.html
- 对应来源：SRC-01-0429
- 版本状态：CMake 官方在线手册；本次检索页面标示 CMake 4.5.1 文档
- 访问日期：2026-12-05
- 核心内容：CTest 执行由 CMake 测试配置注册的测试，支持按名称/标签筛选、失败输出、JUnit XML、重复执行、失败重跑、测试清单查看及 dashboard 模式。
- 伺服系统应用：可统一调度 GoogleTest 可执行文件、驱动模拟器、协议测试、配置校验脚本和硬件台架入口；使用标签区分 unit、integration、SIL、PIL、HIL、bus、long-run 等类别；以 JUnit 结果供 CI 汇总。
- 工程注意：CTest 的测试发现成功不代表测试已执行；空测试集应配置为错误；重复执行和失败重跑应保留每次运行标识，不能把偶发失败重试后通过覆盖原始失败。
- 限制：CTest 是测试驱动器，不负责自动保证测试环境隔离、设备安全、测试判据正确或硬件资源管理。