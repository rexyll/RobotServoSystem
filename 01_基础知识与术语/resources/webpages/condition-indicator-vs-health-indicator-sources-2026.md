# Condition Indicator 与 Health Indicator 术语边界资料摘要（56.193）

> 获取日期：2026-12-09。仅保存允许的技术摘要与公开链接，不复制受版权保护全文。资料用于明确不同命名体系的差异，并不构成机器人伺服系统产品标准。

## SRC-01-1004 — MathWorks Predictive Maintenance documentation
- URL: https://www.mathworks.com/help/predmaint/gs/what-is-predictive-maintenance.html
- MathWorks工具文档把Feature作为处理变量的上位词，把Condition Indicator定义为经过选择、对识别系统行为有用的特征，把Health Indicator定义为多个Condition Indicator融合的单一指标，适用于其Predictive Maintenance工具流程。
- 这一划分有助于把部件/故障模式特定的信号特征与综合健康状态指标分层。它是厂商软件文档中的术语约定，不可升级为跨行业统一定义。

## SRC-01-1005 — U.S. Army ADS-79A-HDBK Appendix C
- URL: https://www.dau.edu/sites/default/files/Migrated/CopDocuments/ads%2079a%201.pdf
- 附录C分别给出CI和HI定义：CI为由传感器导出的、与特定故障/失效模式相关的可检测物理现象测量；HI为由单个CI或多个CI形成的维护需求指标。
- 该资料来自航空器Condition-Based Maintenance场景，可作为区分单项故障相关状态特征与较高层维护/健康指标的例证，但不替代机器人伺服产品标准。

## SRC-01-1006 — PHM Society 2022 paper
- DOI: https://doi.org/10.36001/phmconf.2022.v14i1.3142
- Kazemi、Du和Sadjadi的论文（2022-10-28）明确说明，其论文把HI定义为从原始信号导出的feature，而其他文献/术语体系可能将同一feature称作CI。
- 论文给出HI候选指标的identifiability、compactness、noise robustness、monotonicity与estimation error等评价维度。指标是否需要单调、归一化或融合取决于具体诊断/预后目标和命名约定。

## 本知识库的数据模型决策

- **Health Indicator (HI)**：作为部件/设备健康状态或退化程度的上层量化表征。通常由一个或多个CI经选择、变换、归一化或融合形成；外部文献也可能把单一特征直接称作HI，因此每个条目/数据集必须说明是单特征直用还是多特征综合输出。
- **Condition Indicator (CI)**：作为从状态监测数据获取或计算、与特定部件状态/异常/故障模式相关的测量特征指标。它可单独用于区分正常与异常，也可成为HI、诊断或预后模型的输入；不要求多指标融合。
- 此分层是本知识库为了数据模型一致性采用的工作约定，不宣称ISO、MathWorks、ADS-79A和全部PHM论文存在完全一致的HI/CI定义。
- CI或HI均不自动保证对故障模式有辨识力、方向稳定、单调、抗噪或适用于所有工况；应根据目标失效模式和数据验证其质量。
