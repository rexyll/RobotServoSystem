# JSON Schema 2020-12整数数值语义摘要

访问日期：2026-12-11  
对应研究：01.01 / 56.243  
来源编号：SRC-01-1088、SRC-01-1089

## 核心定义

JSON Schema官方 Numeric types 文档说明，JSON没有独立的整数类型和浮点类型：`1`与`1.0`是同一个JSON数值。JSON Schema的`integer`类型接受小数部分为零的数值；如`3.1415926`不符合integer，而字符串`"42"`不符合number/integer。

JSON Schema Draft 2020-12 Validation规范第6.1.1节规定，`type: integer`匹配小数部分为零的数值。第6.1.3节规定，`const`相当于单值`enum`，按实例值是否相等来判断。因此，Schema使用`{"type":"integer","const":1}`时，数值1和1.0均符合；布尔值true、字符串"1"、null和1.25均不符合。

## 对Python实现的注意事项

Python中`bool`是`int`的子类，因此`isinstance(True, int)`为真。若要实现JSON Schema整数语义，应同时处理：
- 接受JSON解析后表示整数值的内建int或float；
- 要求数值等于预期版本；
- 显式排除bool；
- 拒绝字符串、null及非整数数值。

本项目policy_version仅定义为整数值1，故运行时采用精确内建类型集合`(int, float)`加数值相等判断，并显式排除其他Python类型。恢复成功后，checkpoint writer重写为规范整数1。

## 官方资料

1. JSON Schema, *Understanding JSON Schema — Numeric types*：
   https://json-schema.org/understanding-json-schema/reference/numeric
2. JSON Schema, *Draft 2020-12 Validation — Section 6.1.1 type / Section 6.1.3 const*：
   https://json-schema.org/draft/2020-12/json-schema-validation

本摘要仅摘录与数值类型、integer及const有关的要点，不替代原始规范文本。
