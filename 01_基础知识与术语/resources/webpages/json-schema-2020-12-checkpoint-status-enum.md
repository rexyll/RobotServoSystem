# JSON Schema Draft 2020-12 enum与checkpoint状态字段

访问日期：2026-12-11  
对应研究：01.01 / 56.245  
来源编号：SRC-01-1092

## 官方规范

来源：JSON Schema Draft 2020-12 Validation，§6.1.2 `enum`。  
URL：https://json-schema.org/draft/2020-12/json-schema-validation

规范规定：实例值只有在等于`enum`数组中的某个元素时，才满足该关键字；枚举元素可为任意JSON类型，包括null。

## 对本项目checkpoint v2的解释

Schema中的顶层`status`同时满足：
- `required`列表包含`status`；
- 枚举成员只有字符串`IN_PROGRESS`和`COMPLETED`。

因此，缺失字段以及null、布尔值、数字、数组、对象和其他字符串均不能通过该状态约束。项目恢复逻辑使用精确字符串类型检查，并验证值属于两个成员，避免Python值比较中的类型边界造成歧义。

合法`COMPLETED`状态仍允许恢复：状态校验通过后，运行时按既有续算流程将内存状态改为`IN_PROGRESS`；任务完成后再次持久化为`COMPLETED`。

## 使用边界

本摘要仅解释JSON Schema枚举语义和项目checkpoint状态约束，不替代完整JSON Schema规范，也不表示checkpoint完整性哈希具备签名认证能力。
