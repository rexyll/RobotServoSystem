# 56.455 来源摘要：单圈/多圈绝对编码器位置解码与状态有效性

## SRC-01-1355 — ifm, Absolute encoders in a nutshell
- 官方页面：https://www.ifm.com/na/en/shared/technologies/drehgeber/absolute-encoders
- 访问日期：2026-12-20。
- 相关内容：单圈绝对位置与多圈轴位置区分；多圈位置由圈内圆盘位置与圈数信息组成；页面说明其所述产品绝对位置在断电后仍可用，但这是产品架构能力说明，不泛化为所有绝对编码器保证。

## SRC-01-1356 — HEIDENHAIN, ECI/EBI 4000 series
- 官方产品页：https://www.heidenhain.com/products/encoders/rotary-encoders/internal/ebi-4000
- 访问日期：2026-12-20。
- 相关内容：该产品系列列出最多 65,536 圈的多圈功能，并说明其多圈版本采用电池缓冲圈数计数器。用于说明断电保持方案/容量可能是产品实现细节；不推断其他编码器的保持方式或容量。

## SRC-01-1357 — BiSS Interface Association, Electronic Datasheet: Absolute Encoder, Rev A1
- 官方 EDS PDF：https://biss-interface.com/wp-content/uploads/2026/10/BiSS_EDS_VER32_datasheet_A1en.pdf
- 访问日期：2026-12-20。
- 相关内容：BiSS 绝对旋转编码器数据通道的 MT（多圈）、ST（单圈）、error、warning 和 CRC 字段组织；用于协议适配层字段映射背景。本专题不引用其位序/CRC 多项式细节，不实现原始位流解析。

## SRC-01-1358 — BiSS Interface Association, BiSS Safety
- 官方页面：https://biss-interface.com/technology/biss-safety/
- 访问日期：2026-12-20。
- 相关内容：页面说明 CPW/SPW 双位置字、MT/ST、error/warning、CRC 和 sign-of-life counter；warning 具体语义可能由传感器厂商定义，error 表示位置无效。用于说明位置值、诊断位、数据完整性和新鲜度属于不同检查维度。BiSS Safety 认证描述仅针对其规定的协议/系统范围，不能等同于本项目模型的安全认证。
