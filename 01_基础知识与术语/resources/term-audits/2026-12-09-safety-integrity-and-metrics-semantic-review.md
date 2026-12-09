# 2026-12-09 56.188 功能安全等级、架构与危险失效度量术语审查

## 审查范围

审查RBS-TERM-0197～0205的PL/PLr/SIL/PFH/PFDavg/DC边界；审查RBS-TERM-0194与0351的CCF重复；新增1408～1411。审查只面向术语词条、来源版本与词条关联，不做系统安全计算。

## 核心审查记录

| ID | 原问题 | 决策/修订 |
|---|---|---|
| 0194 | 与0351重复表示共因失效 | 保留ID，改为历史非首选条目并映射至0351 |
| 0197/0198 | IEC 62061来源版本仍停留AMD1:2024 | 更新关联到IEC 62061 Edition 2.2，并保留ISO/IEC 61800适用来源 |
| 0200 | PL定义过短，未强调实现能力 | 增加SRP/CS边界及类别、MTTFd、DCavg、CCF的评价关系 |
| 0201 | PLr可能被误解为产品选择等级 | 明确由具体应用风险评估确定，ISO 13849-1不替具体应用指定PLr |
| 0202 | SIL标准版本不完整 | 更新IEC 62061、IEC 61800-5-2与IEC 61508版次；2026版PRV不当作已发布最终版 |
| 0203 | 英文名称“Probability ... per Hour”把频率误写为概率；PFH/PFHd缩写未注明语境 | 改为Average Frequency of Dangerous Failure per Hour，首选PFH，说明PFHd为ISO 13849常见符号 |
| 0204 | 来源错误挂接IEC 61800-5-2及IEC 62061，暗示低需求模式适用 | 仅保留IEC 61508系列来源及Siemens受限示例；说明PFDavg是按需平均概率，不是每小时频率 |
| 0205 | DC与DCavg混入同一缩写/别名 | 保留通用DC；将DCavg拆为新条目1410 |
| 0351 | CCF规范词条缺少与安全诊断覆盖关系 | 保留为唯一活动首选，补关联0205 |
| 1408 | 缺少危险失效平均时间 | 新增MTTFd，限定于危险失效及其条件/模型 |
| 1409 | 缺少ISO 13849 SRP/CS类别独立词条 | 新增B/1/2/3/4架构类别，明确区别停止类别0/1/2 |
| 1410 | 缺少DCavg独立词条 | 新增，禁止把普通检测Recall当作DCavg |
| 1411 | 未将低/高需求和连续运行模式独立管理 | 新增功能安全运行模式，区别机器人操作模式和CiA 402运行模式 |

## CCF映射核查

- 0194原始定义：由一个共同原因导致多个冗余单元在相关时间范围内发生失效。
- 0351规范定义：由同一原因或共同影响同时导致多个对象失效，从而破坏冗余或隔离假设的失效。
- CSV原唯一活动入向引用：RBS-TERM-0205。
- 处理：0205的related_terms由0194改为0351；0194自指向0351；新增datasets/terminology-id-mapping.csv映射行；保留历史ID、源记录和旧语义；不删除/重编号。
- 对56.137和56.140专题正文扫描未发现直接引用RBS-TERM-0194编号；其他文档若历史上引用0194，应按映射表检索解释，后续新引用均使用0351。

## 来源核查

- ISO 13849-1:2023 Edition 4：官方页面标示Published；适用high demand/continuous modes，不适用low demand；不指定某具体应用的安全功能或PLr。
- IEC 62061:2021+AMD1:2024+AMD2:2026 CSV Edition 2.2：IEC页面列发布日期2026-03-20。
- IEC 61508-1:2010 Edition 2.0：IEC目录列为Valid；IEC 61508-1:2026目前为PRV/CFDIS，预计正式发布2027-01-22。
- IEC 61508-4:2010 Edition 2.0：官方目录描述其包含IEC 61508第1～7部分术语定义；IEC 61508-4:2026当前为PRV/CFDIS，未作为已发布版使用。
- IEC 61508-6:2010：官方目录摘要包括硬件失效概率、诊断覆盖和CCF量化应用指导。
- Siemens SIMATIC Safety V21：将PFDavg列于low demand，将PFH列于high demand/continuous；数值为指定产品和条件数据，只作为产品文件例证。

## 静态验证

- CSV：1,411条记录，14列。
- ID：RBS-TERM-0001～RBS-TERM-1411唯一连续。
- 所有source_id均可在sources.md中解析。
- 所有related_terms目标均存在。
- 新增来源SRC-01-0999、1000、1001均存在且各登记一次。
- 新增术语1408～1411均存在且被CSV关系目标解析。
- 仅1165、1181仍为空source_id，均为此前保留的历史映射项。
- 0194状态为历史映射；无活动术语related_terms仍指向0194；0205已指向0351。
- 历史映射CSV新增0194→0351，incoming_referrer_ids记录0205。

## 验证边界

GitHub Actions push工作流#286（run 48261312311，head 0fb6f7e5bd8b2d5c63364501770f06523e56ab50）成功：test与collector-integration-smoke两个job均成功；test job完成安全审计工具编译和unit tests/template audits，Collector job完成软件级集成smoke。该工作流不执行SISTEMA项目计算、Markov/PFH计算、真实风险评估、PLr/SIL目标分配、设备安全手册核验、硬件故障注入、HIL、机器人停止时间/距离测量或功能安全认证。它是知识库静态数据与来源引用检查，不能作为任何安全功能实现/验证证据。
