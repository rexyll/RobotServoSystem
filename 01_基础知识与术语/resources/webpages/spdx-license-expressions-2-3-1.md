# SPDX License Expressions — Specification 2.3.1

- 官方规范：https://spdx.github.io/spdx-spec/v2.3.1/SPDX-license-expressions/
- SPDX License List：https://spdx.org/licenses/
- 访问日期：2026-12-05
- 来源编号：SRC-01-0398

## 核心内容
SPDX License Expression 使用标准许可证标识符及组合运算符表达许可证条件。常用运算符包括 OR（存在可选许可路径）、AND（需同时满足多个许可条件）和 WITH（许可证与特定例外组合）；括号用于明确组合优先级。还支持 LicenseRef 表达未纳入 SPDX License List 的自定义许可标识。

## 对机器人伺服系统的映射
- 在 SBOM 中区分组件的单一许可证、可选许可证和叠加义务。
- 解析表达式时保留括号、例外和许可证版本限定，不将 OR 误读为 AND，或反之。
- 对 LicenseRef 关联原始文本、适用文件/组件、批准记录和审查人。
- 自动化工具只负责语法解析和候选识别，复杂兼容性与组合分发问题交由专业人员审查。

## 适用边界
许可证表达式描述已识别或声明的许可条件，不自动证明声明准确，也不裁定两个组件组合后的法律兼容性。使用时应绑定规范版本。