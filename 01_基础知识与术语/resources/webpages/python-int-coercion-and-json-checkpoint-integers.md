# Python int转换与JSON checkpoint整数计数语义

访问日期：2026-12-11  
对应研究：01.01 / 56.244  
来源编号：SRC-01-1090、SRC-01-1091

## Python int()行为

Python 3.15官方Built-in Functions文档说明：
- `int(number)`从数值构造整数；`int(string)`可解析整数文本。
- 浮点数转为int时会向零截断，例如`int(123.45)`得到123。
- 因此，对checkpoint字段直接调用`int(value)`会接受部分Schema不允许的输入：如字符串"0"可被解析，1.5会被截断为1，不能把该转换当作字段验证。

## bool与int的关系

Python 3.15官方Built-in Types文档指出，bool是int的子类型。因而仅检查`isinstance(value, int)`不能排除布尔值。JSON checkpoint中的`true`/ `false`应明确拒绝作为integer计数。

## 项目采用的验证规则

Schema既有约束为`resume_count`必需、`type: integer`、`minimum: 0`。运行时因此采用：
- 精确内建int/float类型，排除bool和string；
- float必须有限且无小数部分；
- 数值不小于0；
- 通过后规范化为内建int。

这允许JSON整数值的`0`与`0.0`两种表示，同时拒绝字符串、布尔值、null、负数及分数计数。

## 官方资料

1. Python Software Foundation, Python 3.15 Built-in Functions — `int()`：
   https://docs.python.org/3.15/library/functions.html#int
2. Python Software Foundation, Python 3.15 Built-in Types — Numeric Types:
   https://docs.python.org/3.15/library/stdtypes.html#numeric-types-int-float-complex
