# CycloneDX — License and Copyright Evidence in SBOM

- 官方指南：https://cyclonedx.org/guides/OWASP_CycloneDX-Authoritative-Guide-to-SBOM-en.pdf
- 相关标准入口：https://cyclonedx.org/specification/overview/
- 访问日期：2026-12-05
- 来源编号：SRC-01-0402

## 核心内容
CycloneDX SBOM 支持用 SPDX 许可证标识符和许可证表达式记录开源组件的声明许可证，并可通过 evidence 记录观察到的许可证和版权声明。指南将 BOM 视为软件供应链与许可证合规流程中的证据材料之一，强调生成、分发、归档过程应有记录。

## 对机器人伺服系统的映射
- 将声明许可证与扫描观察结果分开记录，避免把检测到的文本当作权利人授权的最终证明。
- 为静态库、动态库、固件模块和源代码片段保存许可证证据及其文件/组件范围。
- 将 CycloneDX 中的许可证数据与 SPDX License List 版本、人工审查结果和发布交付物关联。
- 在格式转换时验证许可证表达式、例外和版权证据未丢失。

## 适用边界
扫描观察到的许可证或版权文本可能误判、缺失或无法覆盖代码片段的真实来源；SBOM 不能代替许可证全文和合规审查。