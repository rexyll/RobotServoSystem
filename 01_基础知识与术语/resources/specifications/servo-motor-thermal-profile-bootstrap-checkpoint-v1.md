# 伺服电机热模型 Profile Bootstrap 增量缓存与Checkpoint技术规范 v1

## 目的

给56.219的自适应Profile Bootstrap区间和56.221的B复制数精度阶梯增加可复用复制结果与持久化恢复能力。该规范只定义计算状态管理，不修改Bootstrap LR统计量或端点精度判据。

## CLI

    python servo_motor_thermal_profile_bootstrap_precision.py input.json --checkpoint ./state/servo-thermal-bootstrap-checkpoint.json --checkpoint-every-replicates 5 --output result.json

- 第一次运行：checkpoint不存在时创建格式版本1的状态文件。
- 后续运行：checkpoint存在时自动恢复。
- --checkpoint-every-replicates 默认5，允许1～100；设置为1可使每个完成的复制均持久化。
- 未指定--checkpoint时仍启用当前进程内的增量缓存，但进程结束后不保留。
- --output仍是最终结果JSON，不是checkpoint。

## 缓存身份

一个Profile null点的cache key为规范化JSON输入SHA-256。计算输入包括模型/数据/协方差、拟合参数、null值、派生seed、置信水平、优化器设置等；仅排除B。任何cache entry还包含自身case fingerprint，以便在加载时再次校验。

不能使用四舍五入或邻近浮点数匹配cache key。对不同null值的LR分布、不同seed、不同模型、不同数据/误差协方差或不同优化器预算不共享attempt记录。

## Attempt记录与PRNG状态

一次attempt记录字段：
- lr：拟合成功时为有限非负LR；失败时必须是null；
- failed：复制是否失败；
- nonnested_numerical：嵌套LR次序反转计数；
- unrestricted_nonconverged、constrained_nonconverged：两类优化器非收敛标记计数。

每个attempt提交后同步保存random.Random内部状态。恢复时通过setstate恢复，之后只生成缺失的复制。最终经验LR分布依次取所需前B个attempt中的有效LR，按既有分位数规则计算。

## Checkpoint头

| 字段 | 含义 |
|---|---|
| format / format_version | 文件类型与格式版本 |
| run_definition_sha256 | 不含B阶梯列表的配置定义指纹 |
| source_fingerprint_sha256 | 核心计算Python源码指纹 |
| environment | Python实现/完整版本及random state版本 |
| bootstrap_replicate_schedule | 旧阶梯必须是新阶梯的准确前缀 |
| random_seeds | seed序列 |
| status / resume_count | 当前状态及恢复次数 |
| replicate_cache | 逐Profile null点缓存 |
| integrity_sha256 | 除自身外全文件内容的规范化SHA-256 |

## 持久化策略

同目录创建临时文件，写入UTF-8 JSON，flush+fsync，使用os.replace原子替换目标路径，并在支持的平台上fsync目录。异常退出时尽力保存当前内存cache。单个checkpoint只允许一个写入进程；不要多进程并发共享。

## 兼容规则

恢复前必须满足：
1. checkpoint格式版本匹配；
2. checkpoint完整性摘要匹配；
3. run definition匹配；
4. 源码指纹匹配；
5. Python实现、完整版本号、random状态版本匹配；
6. 旧B阶梯是新B阶梯的精确前缀；
7. 每个cache entry的case fingerprint、attempt schema和PRNG状态有效。

任一条件不满足，拒绝恢复并要求新建checkpoint；不能自动“尽量恢复”或跳过不兼容缓存。

## 审计指标

每个运行记录缓存条目新增数、复用Bootstrap复制数、新增Bootstrap复制数；保留耗时和profile point数量。B20→B40同一Profile点的理想缓存账本为复用20、新增20。端到端耗时受模型规模、优化器、机器、网格点和checkpoint频率影响，不承诺固定加速比。

## 不属于本规范的内容

不包括异步任务队列、进程间锁、远程对象存储、跨Python版本PRNG状态转换、浮点坐标近似命中、整个Profile搜索树增量化、统计停止规则重设或真实电机验证。
