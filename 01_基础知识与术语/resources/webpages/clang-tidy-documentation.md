# clang-tidy 官方资料摘要

- 官方文档：https://clang.llvm.org/extra/clang-tidy/
- 核验日期：2026-12-05
- 能力：基于 Clang 的 C++ lint/检查框架，可诊断风格、接口误用和可静态推断的缺陷；支持模块化检查和自定义检查。
- 配置：推荐使用 compilation database，使分析参数与真实构建保持一致；可集成 Clang Static Analyzer 检查。
- 工程用途：建立版本化 clang-tidy 配置、分模块告警基线和代码质量门禁。
- 边界：工具启用的检查集不等于完整编码规范符合性。
