# CISA et al. — 2026 Minimum Elements for a Software Bill of Materials (SBOM)

- 官方资源页：https://www.cisa.gov/resources-tools/resources/2026-minimum-elements-software-bill-materials-sbom
- 联合发布通告：https://content.govdelivery.com/accounts/USDHSCISA/bulletins/422a7eb
- 发布日期：2026-07-29
- 访问日期：2026-12-05
- 来源编号：SRC-01-0393

## 核心内容
该联合指导由 CISA、NSA、FBI 和国际合作方发布，更新 2021 年 NTIA SBOM 最低要素。新版细化数据字段，强化组件哈希、许可证、SBOM 工具名称和生成上下文，并强调机器可处理格式。

每个软件版本或更新应关联相应 SBOM；新构建或发布应生成新 SBOM，发现信息更正时应发布修订版本。覆盖范围应包括直接和传递依赖；不同元数据的同一组件实例应分别记录。若依赖清单不完整，SBOM 作者应明确标识 Known Unknowns，并区分未知和有意删减。

## 对机器人伺服知识库的映射
- 对控制器软件、驱动器固件、工程软件和网关固件按产品版本交付 SBOM。
- 记录组件哈希、许可证、生成工具、生成上下文、直接/传递依赖及组件关系。
- 对闭源固件的不可见依赖明确记录未知项和删减项。
- 将 SBOM 与制品哈希、发布 ID、型号、硬件修订和现场实例关联。

## 适用边界
该文件提供 SBOM 最低要素和实践指导，不自动构成所有机器人组织的法律义务。实际采购要求应结合产品风险、合同和适用法规确定。
