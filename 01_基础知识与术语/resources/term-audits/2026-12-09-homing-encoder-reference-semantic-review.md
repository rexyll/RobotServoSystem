# 56.185 机械参考、回零与编码器术语语义审查报告

日期：2026-12-09  
词库版本：main分支当前术语CSV（本轮修改前1,407项/14列）  
审查范围：RBS-TERM-1167、1172、1174、1175、1180、1181、1182、1183、1189

## 1. 结论摘要

- 7条活动缺来源术语补齐项目定义责任和外部边界参考，证据等级保持E0。
- 纠正Home Switch的错误泛化别名“位置传感器”。
- 统一单圈绝对、多圈绝对与软件周期展开的概念边界。
- 将Machine Zero限定为指定机器坐标系的零坐标值；不与机械参考点、Home Switch触发点、Home Position或Joint Zero Offset混同。
- 复核Homing Repeatability的定义边界，不把ISO 9283 pose repeatability误作回零重复性规范。
- 对重复Joint Zero Offset的1181/1189执行保留历史ID的映射治理。

## 2. 术语逐项复核

| Term ID | 本轮结论 | 来源映射 |
|---|---|---|
| 1167 Mechanical Reference Point | E0项目工作定义；物理基准/开关事件/编码器标记必须注明实现层 | SRC-0123、0518、0989 |
| 1172 Home Switch | E0项目工作定义；删除过宽“位置传感器”别名 | SRC-0123、0986、0989 |
| 1174 Single-turn Absolute Encoder | E0项目工作定义；一圈内绝对，不包含累计整圈数 | SRC-0123、0985 |
| 1175 Multi-turn Absolute Encoder | E0项目工作定义；圈数上限和掉电保持依型号 | SRC-0123、0985 |
| 1180 Machine Zero | E0项目工作定义；机器坐标零值可以与机械/应用参考通过偏置分离 | SRC-0123、0517、0987 |
| 1182 Multi-turn Position Unwrapping | E0项目工作定义；强调采样阈值、丢样和重启整圈歧义 | SRC-0123、0988 |
| 1183 Homing Repeatability | E0项目工作定义；与ISO 9283 robot pose repeatability区分 | SRC-0123、0522、0986 |

E0表示这些通用术语的最终工作定义由本知识库受控词汇约定承担；厂商资料不提升成跨厂商标准定义。

## 3. Joint Zero Offset重复项

RBS-TERM-1181与RBS-TERM-1189具有相同中文/英文首选词和相同核心语义。原1181 aliases字段“机器人运动学”、原1189 aliases字段“运动学参数”均属于分类元数据，不构成真实同义词。全局CSV没有其他词条把1181或1189列为related_terms目标，因此可以在保留历史ID的前提下安全合并活动语义：

- 1181：status设为“历史映射（非首选条目）”，清空错误alias，related_terms指向1189。
- 1189：继续为唯一活动首选条目，清空分类误填aliases，备注记录与1181的历史关系。
- 不删除、不重编号任何记录，不改变任何其他术语ID。

## 4. 来源核验和边界

- HEIDENHAIN 09/2026目录（SRC-0985）支持绝对单圈值/多圈转数区别；其技术文章（SRC-0990）进一步介绍电池备份、齿轮和Wiegand计圈架构。PDF网页文本可读取，但截图工具访问该PDF失败；审查中已记录这一限制。
- Rockwell Studio 5000 v38（SRC-0986）：Active/Passive homing、switch/marker序列仅作为CIP实现例。
- Beckhoff AX2000/2500（SRC-0987）：0x607C解释为application zero与machine zero之间的reference offset；这是特定产品家族的旧手册，不能当作所有驱动器行为。
- NumPy 2.5（SRC-0988）：period unwrap补量算法；通用算法假设不自动保证伺服数据链具备完整采样。
- Siemens S7-1500/S7-1500T（SRC-0989）：homing mark可由zero mark或digital input edge提供，reference cam用于选定多个mark之一；仅代表Siemens产品实现。
- ISO 9283:1998（SRC-0522）讨论机器人pose repeatability；本报告仅用其作不同测量对象对照，不主张它规定了Homing Repeatability。

## 5. 静态完整性结果

- 记录数：1,407；列数：14。
- term_id：1,407项唯一且连续。
- 本轮7条活动词条的source_id均非空，且各SRC ID均可在sources.md解析。
- 本轮related_terms：所有目标均存在；1181历史映射目标1189存在。
- 1181/1189活动首选重复：治理后唯一活动首选为1189。
- 全局空source_id记录：13条，其中历史映射1条（1165），待复审活动词条12条。
- 本轮未更改V1.0原始任务基线，未删除/重编号术语。

## 6. 未验证事项

本报告是仓库静态结构和语义边界审查，不是硬件验证：
- 未执行真实Home Switch和Encoder Index触发；
- 未验证绝对编码器断电运动保持、圈数边界或电池故障；
- 未验证多圈展开算法的实时性、最大速度/采样率上限或丢包恢复；
- 未测量真实Homing Repeatability；
- 未执行驱动器、总线、HIL、机器人实机和功能安全测试；
- 未运行新的GitHub Actions CI。
