# 释放抖动术语组语义复核与治理报告（2026-12-06）

## 1. 审查结论

复核RBS-TERM-0292、1027、1112及其相邻实时性指标0293（执行时间）、0294（响应时间）、0295（截止时间违约）和0260（周期事件时刻偏差）。

| 术语ID | 治理后名称 | 处置 | 状态 |
|---|---|---|---|
| RBS-TERM-1112 | 任务释放抖动 / Task release jitter | 保留为唯一活动主条目，明确job实际release相对预期release的偏差与统计口径 | 活动 |
| RBS-TERM-1027 | 原“释放抖动 / Release Jitter” | 保留原ID、定义和来源，映射至1112 | 历史映射 |
| RBS-TERM-0292 | 计划释放至首次执行延迟 / Scheduled-release-to-first-run latency | 保留独立活动概念，纠正原条目将first-run latency命名为release jitter的问题 | 活动 |

本轮不是把三条记录机械合并为一个术语。0292的测量边界跨越预期释放到线程首次真正执行，可能同时包含release偏差和ready后调度等待，因此必须独立保留。

## 2. 三个时间事件及指标公式

对任务实例k，定义：
- e_k：预期/计划释放时刻；
- a_k：实例真实释放且具备进入就绪队列资格的时刻；
- s_k：任务线程首次实际开始执行时刻。

### 2.1 任务释放抖动（RBS-TERM-1112）

单实例有符号release偏差：

\[
\delta_k=a_k-e_k
\]

实时调度模型常为迟到释放指定任务级最大上界J_max。在只考虑非负迟到的模型中：

\[
0\leq \delta_k\leq J_{\max},\qquad a_k\in[e_k,e_k+J_{\max}]
\]

若允许提前释放，则须保留有符号偏差及上下界，不能强行套用只含正值的模型。不同系统可能使用不同汇总统计，因此应明确报告逐实例δ_k、最大迟到界限或观测范围。

### 2.2 ABB/CODESYS的release jitter统计约定

ABB/CODESYS文档把latency定义为任务invocation到actual start of release之间的延迟，并把release jitter定义为观测latency最大值减最小值：

\[
J_r=L_{\max}-L_{\min}
\]

这是特定任务监控实现的峰峰值统计约定。它刻画latency在测试样本中的跨度；当固定offset存在但所有样本相同，其值仍可为零。因此，报告应将其标注为observed latency range/peak-to-peak release jitter，不能无条件代替实时调度模型的单job释放偏差或最大正向界限。

### 2.3 计划释放至首次执行延迟（RBS-TERM-0292）

\[
L_k=s_k-e_k
\]

如果应用实际释放/READY时刻a_k可被观测：

\[
L_k=(a_k-e_k)+(s_k-a_k)=D_k+W_k
\]

其中D_k=a_k-e_k是实例释放偏差，W_k=s_k-a_k是READY至首次运行的调度等待时间。若没有READY事件测点，则只能报告总延迟L_k，不能把它全都解释成release jitter或调度等待。

### 2.4 相邻实时性指标的边界

- 周期长度偏差：相邻同类事件间隔减标称周期；
- 周期事件时刻偏差：事件时间戳相对独立理想时间网格的偏差；任务实际release事件是其一种特定测点；
- 任务释放抖动：预期job release与实际job release/ready时刻的偏差；
- 计划释放至首次执行延迟：预期释放至线程首次实际运行的总时差；
- 执行时间：任务开始执行至结束执行；
- 响应时间：从实际释放/规定释放基准到任务完成，具体起点须写明；
- 截止时间违约：任务完成时刻晚于绝对deadline。

## 3. 来源逐项审查

### 3.1 原0292来源

- SRC-01-0178 / Linux PREEMPT_RT theory：支撑内核可抢占性、线程化中断和实时调度背景，不直接给出项目应用的release jitter定义。
- SRC-01-0180 / ftrace：wakeup_rt等跟踪事件用于分析实时线程被唤醒到实际运行的延迟，适合支持0292的first-run边界诊断。
- SRC-01-0182 / rtla timerlat/osnoise：测量timer IRQ handler和Thread handler时序及OS noise；用于拆分定时器/IRQ和线程调度路径。
- 因此0292仍可保留这三条Linux来源，但名称和定义调整为计划释放至首次执行延迟；这些工具观测结果不等于job进入应用ready queue的真实时刻。

### 3.2 原1027来源

- SRC-01-0486：ETG Distributed Clocks技术概览，支持现场总线DC同步背景。
- SRC-01-0487：ETG.2200同步模式和SM/DC事件触发机制指南。
- SRC-01-0488：IgH 1.6 application time和DC同步API。
- SRC-01-0489：Beckhoff参考时钟和从站本地时钟同步说明。
- SRC-01-0490：Linux PREEMPT_RT调度背景。
- SRC-01-0491：PROFINET IRT计划通信窗口/等时同步概览。
- SRC-01-0492：ETG协议海报，展示DC、SYNC/LATCH和SM参数。
- 这些资料描述网络同步、总线事件和平台调度背景，不能直接定义机器人控制任务job release相对预期release的偏差。全部旧source_id保留在历史行和mapping ledger，未作为1112的直接定义依据。

### 3.3 原1112来源及新增来源

- SRC-01-0504 / Linux rtla：提供OS timer latency、IRQ handler与Thread handler观测方法；属于测量工具资料，不能单独证明应用job release事件。
- SRC-01-0505 / rt-tests cyclictest：用于测量周期线程唤醒延迟，不直接定义release jitter。
- SRC-01-0548 / Lin et al., arXiv:2409.09061v1 (2024-09-02)：§II-B将release jitter定义为job expected与actual release time之间的差，并定义任务级maximum release jitter及对应迟到释放区间。它是学术预印本，不是标准。
- SRC-01-0547 / ABB CODESYS Help：明确区分periodic jitter、latency和release jitter，并给出J_r=L_max−L_min的监控统计公式。属于厂商特定运行时监控口径，不推广为所有RTOS/调度模型的唯一标准定义。

资源摘要：resources/webpages/task-release-jitter-and-release-to-run-latency.md。

## 4. 历史ID与引用治理

- RBS-TERM-1112保留为唯一活动任务释放抖动条目；添加预期/实际释放时刻模型、逐实例偏差和最大界限说明，并明确ABB/CODESYS峰峰值统计口径。
- RBS-TERM-1027保留原ID、定义、范围、source_id和版本元数据，状态改为“历史映射（非首选条目）”，映射至1112。
- 统计时未发现其他词条通过related_terms引用1027，因此无入向引用需要迁移；1027自身related_terms改为1112。
- RBS-TERM-0292未删除或合并，改名并重定义为计划释放至首次执行延迟；保留其与0260、0293和0294的交叉关系，增加与1112的关系。
- 0260增加1112相关关联；0293执行时间和0294响应时间保持独立。

## 5. 正文与知识库同步

已同步01.01正文：
- 51.8：补充任务释放抖动与release-to-first-run latency的边界；
- 56.28.2：分开任务release jitter与计划释放至首次执行延迟；
- 56.28.3：把原先误称为release jitter的“定时器到期至线程开始运行”改为总的release-to-first-run latency，并分开实际release与调度等待；
- 56.87.5：明确任务release偏差与周期长度偏差/事件时刻偏差的差异；
- 56.91.2和56.91.24：补充job release与first-run测点及统计方法。
同步更新全局CSV、历史ID映射台账、sources登记、专项报告、来源摘要、章节README、全局碰撞盘点、根Taskplan和当日日志。

## 6. 一致性检查及范围限制

- 术语CSV仍为1205条记录、14列，ID保持唯一连续。
- 历史ID映射累计11条；活动术语1194条。
- source_id引用缺失0；related_terms目标缺失0。
- 释放抖动碰撞组当前活动首选词重复已解除；当前活动首选词重复组统计（去除首尾空格，英文不区分大小写）：中文75组、英文80组。其他术语碰撞仍是人工复核候选。
- 本轮属于公开资料核验和知识库治理；未在真实伺服硬件、机器人实机或HIL环境中测量任务释放抖动、Linux timerlat或端到端延迟，没有新增实测数值或硬实时保证结论。

## 7. 后续工作

下一优先候选为CPU亲和性组RBS-TERM-0964、1032、1126；需要先区分CPU affinity（任务/线程允许运行的CPU集合）、IRQ affinity（中断投递CPU集合）和CPU isolation（隔离核/调度域配置），不得因同名而机械合并。01.01内部研究游标保持56.101；01.01未验收，不进入01.02。
