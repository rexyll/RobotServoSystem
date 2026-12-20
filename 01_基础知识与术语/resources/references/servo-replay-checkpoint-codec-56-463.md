# 56.463 来源摘要：历史状态检查点版本化 JSON 编解码

## SRC-01-1386 — Bray, The JavaScript Object Notation (JSON) Data Interchange Format, RFC 8259, December 2017
- RFC：https://www.rfc-editor.org/rfc/rfc8259
- 访问日期：2026-12-20。
- 相关章节：Section 4 “Objects”, printed page 6；Section 8 interoperability notes。
- 用途：JSON object member names 应唯一；重复成员名可能造成解析器行为不一致。用于本专题采用 duplicate-key reject 的严格 schema 策略。
- 本专题只定义项目内 canonical JSON 编码规则，不声称 RFC 8259 提供通用 canonicalization 标准。

## SRC-01-1387 — Python Software Foundation, json — JSON encoder and decoder, Python 3.15 documentation
- 文档：https://docs.python.org/3/library/json.html
- 访问日期：2026-12-20。
- 相关 API：json.dumps(sort_keys, separators, allow_nan)、json.loads(object_pairs_hook, parse_constant)。
- 用途：确定性键排序/紧凑序列化，以及重复键和 NaN/Infinity 处理扩展点。Python 默认解码器接受 NaN/Infinity 扩展值，因此本专题显式拒绝。
- 代码只使用 Python 标准库 API，不依赖第三方 JSON 实现。

## SRC-01-1388 — NIST, Secure Hash Standard, FIPS PUB 180-4, August 2015
- 文档：https://doi.org/10.6028/NIST.FIPS.180-4
- NIST 页面：https://csrc.nist.gov/pubs/fips/180-4/upd1/final
- 访问日期：2026-12-20。
- 相关内容：SHA-256 生成 256-bit message digest；digest 可用于检测消息内容是否变化。
- 用途：本专题 payload/state digest 的算法背景。摘要不能代替数字签名、MAC、来源认证或防回滚机制。
