# GoogleTest 与 CMake 测试集成摘要

- GoogleTest Primer：https://google.github.io/googletest/primer.html
- CMake GoogleTest 模块：https://cmake.org/cmake/help/latest/module/GoogleTest.html
- 核验日期：2026-12-05
- 主题：GoogleTest 断言、测试夹具和参数化测试；CMake 的 gtest_add_tests 与 gtest_discover_tests 用于测试注册/发现。
- 关键区别：ASSERT_* 失败会终止当前测试函数；EXPECT_* 允许继续收集后续失败。gtest_discover_tests 通过执行测试程序发现测试，对交叉编译场景有适用限制。
- 工程用途：C++ 单元测试和 CTest 自动化集成。
