# Checkpoint replicate-cache Schema与PRNG状态来源摘要（2026-12-11）

## SRC-01-1093 — JSON Schema Draft 2020-12

官方规范：
- Validation: https://json-schema.org/draft/2020-12/json-schema-validation
- Core: https://json-schema.org/draft/2020-12/json-schema-core

本研究使用的约束语义：
- Validation §6.4.2 的 `minItems` 约束数组最小元素数；§6.4.3 的 `uniqueItems` 约束元素唯一性。
- Validation §6.5.3 的 `required` 要求实例对象包含列出的属性。
- Core §10.3.2.3 的 `additionalProperties` 对未由 `properties` 或 `patternProperties` 匹配的属性值应用子Schema；§10.3.2.4 的 `propertyNames` 对对象中的每个属性名应用字符串Schema。
- 这些约束用于描述replicate_cache条目的键格式、状态对象必需字段、attempt记录最小数量及额外字段约束。外层cache key在调用增量校准器之前计算；state.case_fingerprint在输入数据/参数规范化之后计算，因此两个摘要可能不同。运行时分别检查二者是合法SHA-256文本，不强制等值。
- JSON Schema integer的数值模型接受数学上为整数的JSON数值；本项目运行时将允许的integral float规范化为Python int，并明确拒绝bool。

核验等级：E1（JSON Schema官方规范）。访问日期：2026-12-11。

## SRC-01-1094 — Python random模块 getstate/setstate

官方文档：https://docs.python.org/3/library/random.html

`Random.getstate()`返回可捕获生成器内部状态的对象；`Random.setstate(state)`使用此前由getstate取得的状态恢复生成器。项目checkpoint把该状态序列化为JSON数组，在恢复入口先完成数组形状/数值类型规范化，再调用Random.setstate验证状态能否由当前Python运行时接受。

该运行时验证仅确认状态可被当前random实现恢复，不证明跨Python实现/版本的任意兼容性；checkpoint仍通过环境指纹限制恢复环境。

核验等级：E1（Python官方文档）。访问日期：2026-12-11。
