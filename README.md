# Robot Servo System Knowledge Base

机器人伺服系统知识库，面向目前已知的主要机器人形态与应用场景，系统整理伺服驱动与执行系统的原理、设计、实现、选型、集成、验证、维护和供应链资料。

## 目标范围

覆盖工业机器人、协作机器人、移动机器人、人形/双足与四足机器人、并联机器人、SCARA、直角坐标机器人、医疗与手术机器人、外骨骼、无人机、水下机器人、空间及特种机器人、软体/连续体机器人等。

## 项目治理

- 总体任务基线与 Guide/Limit：见 [Taskplan.md](Taskplan.md)。
- 第一版任务基线 V1.0 已冻结；原始任务标题、编号、顺序和范围不得改写，仅更新状态；遗漏只追加修订任务。
- 默认只在 main 分支工作。
- 每日记录存放于 TaskplanRecords/。
- 每个一级章节拥有独立 resources/ 目录；引用的图片、DOC/DOCX、PDF、视频、网页、数据等必须归档到对应章节并登记来源。
- 无法合法保存原件时，保存官方 URL、元数据、访问日期、许可限制和不可保存原因。

## 与 MotionControlAlgorithms 的关系

RobotServoSystem 是独立的伺服系统知识库；MotionControlAlgorithms 是独立的软件工程项目。当前只建立引用和技术追溯，不复制或迁移代码，不修改外部仓库，也不在知识库完成前讨论或实施合并。

## 当前状态

- 第一版计划：已落盘，见 Taskplan.md。
- 章节目录与文档骨架：正在建立。
- 当前进行中任务：01.01 基本概念与定义（内部研究游标56.412（multiprocessing fork/spawn/forkserver 与 flock OFD 引用生命周期验证中）；56.397 swtpm persistent-handle 专项 CI 3/3 通过、无 skip；56.398 TPM NV Counter 基础专项 CI 6/6 通过、无 skip；56.399 TPM2_NV_Increment 响应不确定与崩溃恢复专项 CI 5/5 通过、无 skip；56.400 witness_advanced 中断恢复专项 CI 6/6 通过、无 skip；56.401 UnixIO/TCTI 响应丢弃专项 CI 7/7 通过、无 skip（Run 49717606492，job 153153071737）；56.402 dispatching 延迟到达与未决恢复专项 CI 8/8 通过、无 skip（Run 49718464139，job 153155932787）；56.403 共享 NV Counter 双 writer 冲突专项 CI 9/9 通过、无 skip（Run 49718872790，job 153157278407）；56.404 POSIX flock 跨进程完整事务串行化专项 CI 10/10 通过、无 skip（Run 49719266739，job 153158563496）；56.405 POSIX flock owner SIGKILL 后的事务恢复专项 CI 12/12 通过、无 skip（Run 49719927288，job 153160757483）；56.406 lease/fencing 协议模型 validate 8/8 通过（Run 49746850163，job 153248435319）；56.407 fork-inherited flock 恢复 2/2 通过（Run 49758053109，job 153285730070）；56.408 fork-child 显式 LOCK_UN TPM 冲突 2/2 通过（Run 49772726068，job 153335356454）；56.409 独立 OFD LOCK_UN 负向对照 1/1 通过（Run 49795132656，job 153412499554）。上述均为 Linux/swtpm/libtpms 专项或协议模型证据，不代表物理 TPM/HIL；56.369 同一 st_dev、不同 bind mount ID 的 EXDEV 已通过远程专项测试；Windows 原生锁仍未实现；V1.0 任务基线保持不变）。
- 完整任务与状态以根目录 Taskplan.md 为准。

## 56.229 Bootstrap checkpoint输出路径冲突与结果发布恢复
- CLI在获取锁前禁止结果输出覆盖checkpoint或锁sidecar；路径预检同时检查规范路径和现存文件身份，识别符号链接/硬链接别名。
- 验证checkpoint已COMPLETED但结果文件尚未发布时的SIGKILL恢复；正式CLI重启后复用checkpoint cache并重新发布结果。
- checkpoint v2与lock metadata v1保持不变；本轮不覆盖预检后外部路径篡改、网络文件系统或掉电持久性。

### 56.229 CI复验
- FRACAS/Taxonomy [48531827545](https://github.com/rexyll/RobotServoSystem/actions/runs/48531827545)：168/168测试、checkpoint专项40/40、21/21 CLI smoke test、49/49工作流步骤通过。
- Servo safety timing audit [48531827600](https://github.com/rexyll/RobotServoSystem/actions/runs/48531827600)：test与collector-integration-smoke均success。
- 补充验证stdout的BrokenPipeError：失败退出后锁释放、完成checkpoint保留，可重启CLI并将结果发布到有效文件路径。

### 56.229 最终扩展CI复验（169/169）
- FRACAS/Taxonomy [48532646861](https://github.com/rexyll/RobotServoSystem/actions/runs/48532646861)：18模块169/169、checkpoint专项41/41、21/21 CLI smoke、49/49步骤成功。
- Servo safety timing audit [48532647273](https://github.com/rexyll/RobotServoSystem/actions/runs/48532647273)：两个作业均成功。

## 56.230 Bootstrap checkpoint硬链接别名拒绝
- 对现存checkpoint检查文件类型和`st_nlink`；硬链接数不是1时，在sidecar创建前fail closed。
- 在锁获取后、checkpoint读取前及原子替换前复查，新增4项专项测试。
- 研究报告：`01_基础知识与术语/01.01_补充研究_56.230_伺服电机热模型Bootstrap_checkpoint硬链接别名拒绝.md`。
- 代码提交：09dce787c8b274e0da13b056060bd508a4d5e23a；本轮CI仍待最终复核。

## 56.231 Bootstrap checkpoint父目录fsync失败恢复
- 新增子进程故障注入：在COMPLETED checkpoint经过os.replace后对父目录fsync注入EIO；确认新文件可见但持久性未确认、CLI退出并释放锁。
- 同输入/同checkpoint重启正式CLI，复用缓存并完成输出发布，resume_count=1。
- FRACAS/Taxonomy Run [48553098767](https://github.com/rexyll/RobotServoSystem/actions/runs/48553098767) success：174/174测试、checkpoint 46/46、21/21 smoke、49/49 workflow steps。



## 56.232 Bootstrap checkpoint跨平台目录fsync回退
- 修复`O_DIRECTORY`扩展标志不可用时静默跳过父目录fsync的问题：回退到`O_RDONLY`打开父目录，再用`fstat`/`S_ISDIR`验证描述符类型。
- 目录fsync无论是否有O_DIRECTORY常量都会执行；打开、类型检查或fsync失败均明确报错，不宣称静默降级成功。
- 代码提交：e33d6d7c94c9d4eb8921daa80ec99ba2c7be76bc；FRACAS/Taxonomy Run [48554320893](https://github.com/rexyll/RobotServoSystem/actions/runs/48554320893) success（176/176测试）。
- 文档索引提交Run [48554710240](https://github.com/rexyll/RobotServoSystem/actions/runs/48554710240) success（176/176测试、48/48 checkpoint、21/21 CLI smoke、49/49工作流步骤）。


## 56.233 Bootstrap checkpoint真实macOS目录fsync验证
- 为FRACAS/Taxonomy workflow增加macOS 26 arm64专项job。真实macOS 26.7.2 / arm64 / Python 3.15.2 runner上，目录fd类型检查和fsync成功。
- macOS checkpoint专项45通过、3项Linux专用进程控制测试跳过；同轮Linux 176/176、checkpoint48/48、21/21 CLI smoke及49/49步骤成功。Run [48555741897](https://github.com/rexyll/RobotServoSystem/actions/runs/48555741897) overall success。
- 本轮不是掉电测试，普通macOS fsync不代表存储设备缓存一定物理刷新。


## 56.234 Bootstrap checkpoint macOS F_FULLFSYNC持久性等级
- 保留默认`os-fsync`，新增macOS opt-in `--checkpoint-durability macos-fullfsync`，对checkpoint临时文件及父目录请求F_FULLFSYNC，并将请求策略记录到完整性保护的checkpoint metadata。
- 历史checkpoint v2仍兼容；不对真实掉电、设备缓存及所有驱动器执行情况作绝对保证。
- Run [48558731218](https://github.com/rexyll/RobotServoSystem/actions/runs/48558731218) success：Linux180/180，macOS强刷新与checkpoint测试成功。


## 56.235 Bootstrap checkpoint F_FULLFSYNC失败恢复与延迟观测
- 新增replace前文件强刷新EIO、replace后父目录强刷新EIO两类故障注入；旧/新checkpoint语义、临时文件清理、flock释放及重试恢复全部通过。
- macOS 26.7.2 arm64 / Python 3.15.2，准确4 KiB payload，每种策略每种操作100个样本；文件同步p50：os.fsync 173.833 µs、F_FULLFSYNC 1,011.458 µs；父目录同步p50：os.fsync 2.875 µs、F_FULLFSYNC 880.938 µs。
- Run [48563582885](https://github.com/rexyll/RobotServoSystem/actions/runs/48563582885) overall success：Linux 18模块182/182、checkpoint54/54、21/21 CLI smoke；macOS checkpoint54项51通过/3项Linux专用skip，原生F_FULLFSYNC探测、CLI smoke和基准artifact成功。
- 完整统计及限制见`01_基础知识与术语/01.01_补充研究_56.235_伺服电机热模型Bootstrap_checkpoint的macOS_F_FULLFSYNC失败恢复与延迟观测.md`；原始JSON已保存到章节resources/datasets，来源SRC-01-1087。
- 本结果仅代表一次GitHub-hosted macOS临时卷，非物理掉电或具体设备持久性证明；01.01仍进行中，V1.0冻结基线不变。


## 56.236 Bootstrap checkpoint F_FULLFSYNC不支持错误处理
- 补充 EINVAL/ENOTSUP 失败关闭测试：文件同步失败时保留旧 checkpoint；替换后目录同步失败时明确区分新文件可见与持久性未确认。
- 不允许在显式 macos-fullfsync 请求失败时静默回退普通 fsync；本轮未修改生产代码。
- Run [#232](https://github.com/rexyll/RobotServoSystem/actions/runs/48570873604) 首次尝试的 macOS job 被取消；单独重跑后 Linux `validate` 与 macOS `Checkpoint directory fsync portability` 两个 job 均 success。macOS 故障恢复测试、F_FULLFSYNC CLI smoke test、基准及artifact步骤全部成功。

## 56.237 Bootstrap checkpoint F_FULLFSYNC目录ENOTSUP后的锁释放与重试
- 新增锁生命周期专项测试：在 `_checkpoint_lock` 持锁期间，临时文件 F_FULLFSYNC 成功、`os.replace` 已发生，父目录 F_FULLFSYNC 注入 `ENOTSUP`。
- 验收异常传播、无普通 `os.fsync` 回退、替换后 checkpoint 可见但目录持久性未确认、临时文件清理；异常退出后必须能重新获取同一 sidecar 的 flock，并在故障解除后重试成功。
- 测试初始提交：ff2c36ea0ebf1c236586f794da2e62728cb7fbca；随后将“无普通 fsync 回退”断言移入 finally，确保异常路径上也必定执行，修正提交：b2b0b600f7ba480170852d7a547da46dc56c922e。FRACAS/Taxonomy Run [#238](https://github.com/rexyll/RobotServoSystem/actions/runs/48575618632) 最终成功（workflow run_attempt=3）：macOS job `149289994733` 与 Linux `validate` job `149290115662` 均 success；macOS 原生能力探测、锁释放/重试测试、F_FULLFSYNC CLI smoke、benchmark及artifact上传步骤全部通过。此前两次 macOS 调度取消，第三次重跑完成双平台验收。生产代码与 checkpoint/lock schema 不变。
- 专题报告、CSV 验收矩阵及 Mermaid 流程图归档于 01_基础知识与术语及其 resources/ 对应目录。


## 56.238 Bootstrap checkpoint F_FULLFSYNC目录ENOTSUP后的CLI进程恢复
- 将56.237的锁内单元测试扩展到正式CLI子进程：模拟macos-fullfsync下临时文件强刷新成功、COMPLETED checkpoint原子替换后父目录F_FULLFSYNC返回ENOTSUP。
- 验收目标：CLI非零退出；已替换的COMPLETED checkpoint保持可见、结果文件尚未发布、临时文件清理；父进程重新获取flock；移除故障后以相同同步策略重启CLI并发布结果。
- 初版测试提交7cac3a8747a418a4d3204b358e4dbf415e4290a5在Run #239/#240暴露断言错误：加载函数把恢复后的内存对象转为IN_PROGRESS，而磁盘checkpoint仍保持COMPLETED。修正提交2890cf93ab73db6aa3a11b67dfdfa5981085e0d5改为检查内存IN_PROGRESS及磁盘字节不变。FRACAS/Taxonomy Run [#241](https://github.com/rexyll/RobotServoSystem/actions/runs/48587787122)最终success（run_attempt=2）：Linux validate job 149311455957 success，checkpoint专项58/58；新增CLI恢复测试ok，后续smoke/schema/resume检查均成功。macOS job 149311452997 success，macOS 26.7.2 arm64/Python3.15.2；checkpoint专项58项中55项通过、3项Linux进程控制测试按设计skip；原生目录/文件/replace后目录F_FULLFSYNC、CLI smoke、benchmark及artifact上传全部成功。Artifact [16425869302](https://github.com/rexyll/RobotServoSystem/actions/runs/48587787122/artifacts/16425869302)，SHA-256 `6cfb5512fe84eb87d1b31ae86b1be1224dc9d3d821ce0279a12a70a46d1ec41e`。
- 本轮通过子进程sitecustomize模拟Darwin/F_FULLFSYNC与ENOTSUP，仅验证CLI控制流和checkpoint恢复，不证明真实卷/设备行为；未修改生产实现、checkpoint v2、lock metadata v1、默认同步模式或V1.0任务基线。


## 56.239 Bootstrap checkpoint恢复时的持久化同步策略继承
- 修复恢复时同步策略意外降级窗口：`--checkpoint-durability` 默认改为 `None`，用于区分参数省略与显式 `os-fsync`。
- 参数省略时继承 checkpoint v2 中 policy v1 的 `requested_mode`；无策略 metadata 的历史 checkpoint 仍使用 `os-fsync`；显式 CLI 参数优先；未知/损坏 metadata fail closed。
- 新增策略解析单元测试及 CLI 子进程跨进程恢复测试：省略策略参数重启后仍调用文件/目录 F_FULLFSYNC，`resume_count=1`。
- 生产提交 `21cde2cb8d86907a4deb537e61c16d9294b87dea`；测试提交 `cf8d93bbf5371c960a917c620229fbbbea9b411c`。
- Run [#243](https://github.com/rexyll/RobotServoSystem/actions/runs/48594898439) 最终成功（attempt=2）：Linux checkpoint 60/60；macOS checkpoint 60项中57通过、3项Linux专用测试skip；macOS 26.7.3 arm64 / Python3.15.2，原生目录与文件 F_FULLFSYNC probe、强刷新CLI smoke和benchmark artifact上传成功。
- Benchmark artifact [16475282032](https://github.com/rexyll/RobotServoSystem/actions/runs/48594898439/artifacts/16475282032)，SHA-256 `6f131e9879649e7928195f517bdd0d81224c85c1d31a1be3dc011a5c9d2f14eb`。
- 研究报告、CSV验收矩阵和Mermaid流程图归档于01_基础知识与术语及其 resources；01.01整体仍进行中，V1.0的23/269冻结基线不变。



## 56.240 Bootstrap checkpoint跨平台恢复策略失败关闭与显式覆盖
- 已保存 `macos-fullfsync` 策略在非 macOS 或缺少 `F_FULLFSYNC` 能力时，省略策略参数必须失败关闭，不得静默回退。
- 拒绝路径要求 checkpoint 字节不变、结果不发布且 flock 可重新获取；显式 `--checkpoint-durability os-fsync` 后允许恢复并写回新策略。
- 新增2项测试，覆盖运行时能力/未知策略拒绝及CLI子进程失败关闭、锁释放和显式覆盖闭环。测试提交 `1487a0dd7ce22a1e4c5bef2dcd4e6ed08b381b15`。
- FRACAS/Taxonomy Run [#245](https://github.com/rexyll/RobotServoSystem/actions/runs/48689234553) success：Linux checkpoint 62/62；macOS 62项中59通过、3项Linux专用测试skip；macOS 26.7.3 arm64 / Python3.15.2 原生F_FULLFSYNC probe、CLI smoke与benchmark artifact均成功。
- 报告、CSV矩阵和Mermaid流程图归档于01_基础知识与术语及其 resources。01.01整体仍进行中，V1.0冻结基线23/269不变。



## 56.241 Bootstrap checkpoint持久化策略metadata字段一致性与恢复失败关闭
- policy v1严格要求五个字段完整且无额外字段；校验policy_version、requested_mode、platform及两个同步API之间的一致性。
- macos-fullfsync只允许记录platform=darwin且文件/目录API均为fcntl.F_FULLFSYNC；os-fsync要求两个API均为os.fsync，但创建platform允许与当前恢复平台不同。
- 同步更新checkpoint v2 JSON Schema条件约束；增加字段矩阵与CLI语义矛盾metadata恢复测试，完整性哈希重算后仍拒绝不一致字段。
- Run [#251](https://github.com/rexyll/RobotServoSystem/actions/runs/48695316851) success：Linux checkpoint 64/64；macOS 64项中61通过、3项Linux专用测试skip；新增resolver/CLI/schema测试通过。
- 报告、CSV矩阵和Mermaid流程图归档于01_基础知识与术语及resources。V1.0冻结基线23/269不变，01.01仍整体进行中。

## 56.242 Bootstrap checkpoint历史兼容性与durability_policy缺失语义
- 历史checkpoint v2只有在完全缺少`durability_policy`字段时才走旧兼容路径并使用`os-fsync`；显式`null`、标量、数组或空对象均失败关闭。
- 新增解析器矩阵及CLI恢复测试：null metadata即使完整性哈希有效仍被拒绝、结果不发布、checkpoint字节不变且锁释放；移除字段后旧v2恢复成功并在下次保存时补写policy v1。
- FRACAS/Taxonomy Run [#253](https://github.com/rexyll/RobotServoSystem/actions/runs/48697505534) success：Linux 66/66；macOS 66项中63通过、3项Linux专用测试按设计跳过。
- 研究报告、CSV矩阵和Mermaid流程图已归档于01_基础知识与术语及其resources目录。本轮不改生产代码、checkpoint v2或默认同步策略。


## 56.243 Bootstrap checkpoint policy_version的JSON整数语义
- 对齐 JSON Schema 2020-12：policy_version接受数值1与1.0（同一整数值），但显式拒绝JSON布尔值、非整数数值、字符串与null；未知版本仍失败关闭。
- 运行时、Schema和CLI恢复已同步；成功恢复后重新写入规范化整数1。FRACAS/Taxonomy Run [#255](https://github.com/rexyll/RobotServoSystem/actions/runs/48702318634)双平台成功：Linux 68/68，macOS 68项中65通过/3项Linux专用skip。
- 官方来源摘要、专题报告、CSV矩阵和Mermaid流程图已归档至01_基础知识与术语及对应resources目录。


## 56.244 Bootstrap checkpoint resume_count非负整数语义
- 修正恢复代码将resume_count经int()静默转换的问题：缺失字段、bool、字符串、null、负数、非整数均失败关闭；完整JSON整数值如2.0可接受，后续增量按整数保存。
- Schema原本已将resume_count定义为必需的非负integer；本轮补齐运行时校验和测试。Run [#258](https://github.com/rexyll/RobotServoSystem/actions/runs/48703821189)成功：Linux 70/70，macOS 67通过/3项Linux专用skip。
- 新增Python官方int转换/布尔子类型来源摘要；研究报告、CSV矩阵、Mermaid流程图及索引已归档。


## 56.245 Bootstrap checkpoint status枚举与恢复失败关闭
- checkpoint v2的status为必需字段，Schema enum只允许IN_PROGRESS和COMPLETED；恢复实现现先严格校验状态，再进行恢复状态重置，拒绝缺失、非字符串和未知值。
- 新增状态值矩阵和CLI闭环：非法状态恢复失败时无结果发布、checkpoint字节不变且锁释放；修复为COMPLETED后恢复成功。Run [#262](https://github.com/rexyll/RobotServoSystem/actions/runs/48706099722) Linux/macOS双平台成功，checkpoint专项两端均72项。
- 专题报告、CSV矩阵、Mermaid流程图和JSON Schema官方规范摘要归档于本章及resources目录。V1.0冻结基线23/269不变，01.01仍进行中。


## 56.246 Bootstrap checkpoint随机种子与当前运行定义一致性

- 恢复时核对checkpoint顶层random_seeds与当前输入的有序随机种子列表；对缺失、非法、重复或不匹配元数据失败关闭。
- Schema同步约束数组长度、唯一性和有符号32位整数范围；JSON integral float按JSON Schema整数语义接受并规范化。
- 专题报告、矩阵、流程图已归档至01_基础知识与术语。FRACAS/Taxonomy Run #264及独立Servo safety timing audit Run #493均已成功，具体job与测试范围见TaskplanRecords/Taskplan-2026-12-11.md。


## 56.247 Bootstrap checkpoint计划数组Schema约束与恢复前缀校验

- 对checkpoint历史计划数组补齐required、长度、整数范围、唯一性和严格递增运行时校验，再验证其与当前计划的精确前缀关系。
- 当前输入计划也在checkpoint创建/恢复之前校验，避免不合法数组先写入checkpoint。
- Schema新增uniqueItems；报告、CSV、流程图已归档。FRACAS/Taxonomy Run #266及Servo safety timing and arbitration audit Run #495均已成功，job和测试范围见TaskplanRecords/Taskplan-2026-12-11.md。


## 56.248 Bootstrap checkpoint缓存条目全量校验
- 恢复时逐条校验replicate_cache，覆盖所有缓存项而非仅检查本轮访问项；包含state/attempt字段、整数数值、LR语义、PRNG状态和observed数据。
- 分别验证map key与case_fingerprint为有效SHA-256文本；两者按输入规范化前后两个阶段计算，不要求相等。Schema增加SHA-256属性名、attempt_records最小长度和observed优化器计数必需字段。
- 新增未引用orphan缓存条目的正式CLI拒绝测试；软件CI验收待完成。


### 56.248 CI验收
- FRACAS/Taxonomy Run [#286](https://github.com/rexyll/RobotServoSystem/actions/runs/48727069047)：Linux checkpoint专项78/78；macOS 78项中75通过、3项Linux专用测试按设计skip；Schema、CLI和恢复smoke全部成功。
- Servo safety audit Run [#504](https://github.com/rexyll/RobotServoSystem/actions/runs/48727147168)：test与collector-integration-smoke成功。


## 56.249 Bootstrap checkpoint完成态元数据
- COMPLETED状态必须携带completed_overall_status字符串；IN_PROGRESS允许字段缺失。
- Schema与恢复入口增加条件required和类型校验；CLI失败关闭与修复重试通过。FRACAS/Taxonomy Run [#290](https://github.com/rexyll/RobotServoSystem/actions/runs/48728371685) 与 Servo safety audit Run [#510](https://github.com/rexyll/RobotServoSystem/actions/runs/48728465570) 均成功。


## 56.250 Bootstrap checkpoint锁sidecar Schema实例验证
- 增强测试：读取真实`.lock` sidecar JSON，按其Schema核验完整字段集合、类型/常量、PID最小值、hostname长度、完整UTC-Z时间戳和64位小写SHA-256。
- 保留内核flock排他性和checkpoint字节不变检查；未修改生产运行时及Schema文件。
- 测试提交`26e96be72677ce17383c05e4cf2b9ccf8eb09867`；
- FRACAS/Taxonomy Run [#48730113047](https://github.com/rexyll/RobotServoSystem/actions/runs/48730113047) success：Linux validate与macOS portability两个job均success；Linux checkpoint专项80/80通过，macOS 80项中77项通过、3项Linux SIGSTOP/SIGCONT/SIGKILL专用测试按设计skip。新增sidecar实例/Schema断言和Schema结构断言均通过；macOS原生目录/文件同步探测、故障恢复和4 KiB benchmark成功，artifact [16493053884](https://github.com/rexyll/RobotServoSystem/actions/runs/48730113047/artifacts/16493053884)上传成功。
- Servo safety timing and arbitration audit Run [#48730113108](https://github.com/rexyll/RobotServoSystem/actions/runs/48730113108) success：test job `149797109046`与collector-integration-smoke job `149797109553`均success。


## 56.251 CLI结果原子发布的POSIX父目录fsync回退
- POSIX CLI输出发布统一复用`_fsync_directory`，补齐缺少`O_DIRECTORY`时的`O_RDONLY + fstat`回退；非POSIX平台行为不变。
- 新增正常回退、非目录描述符拒绝及replace后可见提交测试。FRACAS/Taxonomy Run [#48733096956](https://github.com/rexyll/RobotServoSystem/actions/runs/48733096956) Linux 82/82；macOS 79通过/3项Linux专用skip，两个job均success。


## 56.252 CLI结果父目录fsync失败后的checkpoint恢复闭环
- 新增正式CLI跨进程故障测试：仅在结果文件完成os.replace并可见后，对父目录fsync注入EIO。
- 验证首次CLI失败退出后checkpoint仍为COMPLETED、结果可见、flock释放且无临时文件；关闭故障后重新启动CLI可恢复并完成结果发布，resume_count=1。
- 测试提交：25d747f01e1f9339dfbc6cd005003aecb0c247e2；跨平台注入修正：f5390b972404afe2dea25fedf9338555f6297fc6。
- FRACAS/Taxonomy Run [#48734773007](https://github.com/rexyll/RobotServoSystem/actions/runs/48734773007) success：Linux 83/83；macOS 80通过/3项Linux专用skip，两个job均success。
- 研究游标56.252；01.01继续进行中，V1.0冻结基线23/269不变。测试不代表真实掉电、设备缓存持久性、HIL或伺服实机验证。


## 56.253 CLI结果父目录打开失败后的checkpoint恢复闭环
- 新增正式CLI子进程测试：结果文件完成os.replace后，注入父目录os.open的EACCES，验证结果可见、checkpoint保持COMPLETED、flock释放及重试恢复。
- 关闭故障后使用相同输入与checkpoint重启，成功发布结果，resume_count=1。
- 测试提交：ba1c7614ae1d11b6c27afa8f7f0e151ee64feb6d。
- FRACAS/Taxonomy Run [#48735871940](https://github.com/rexyll/RobotServoSystem/actions/runs/48735871940) success：Linux 84/84；macOS 81通过/3项Linux专用skip，两个job均success。
- 研究游标56.253；01.01继续进行中，V1.0冻结基线23/269不变。


## 56.254 Bootstrap结果父目录fstat失败恢复
- 新增正式CLI故障注入：结果已由os.replace发布、父目录已打开后，目录描述符os.fstat抛出EIO；同时确认finally关闭fd。
- 验证结果仍可见、checkpoint保持COMPLETED、flock释放；关闭故障重启后复用checkpoint并成功发布，resume_count=1。
- FRACAS/Taxonomy Run [#48739854297](https://github.com/rexyll/RobotServoSystem/actions/runs/48739854297) success：Linux 85/85；macOS 82通过/3项Linux专用skip，两个job均成功。
- 研究游标56.254；V1.0冻结基线23/269不变，01.01进行中。


## 56.255 Bootstrap结果父目录close边界恢复
- 新增正式CLI故障注入：结果父目录fsync成功后，执行真实目录fd close，再于close边界报告EIO；验证描述符已关闭、结果仍可见、checkpoint保持COMPLETED、flock释放与重试恢复。
- 关闭注入后重启同一CLI，复用checkpoint并成功发布结果，resume_count=1。
- FRACAS/Taxonomy Run [#48741403277](https://github.com/rexyll/RobotServoSystem/actions/runs/48741403277) success：Linux 86/86；macOS 83通过/3项Linux专用skip，两个job均成功。
- 研究游标56.255；V1.0冻结基线23/269不变，01.01进行中。


## 56.256 完成态checkpoint父目录close失败恢复
- 新增正式CLI故障注入：checkpoint已原子替换为COMPLETED且父目录fsync成功后，执行真实目录fd close，再于close边界报告EIO。
- 验证首次CLI失败时完成态checkpoint可读、result尚未发布、flock释放；关闭注入后重启，复用checkpoint并成功发布result，resume_count=1。
- FRACAS/Taxonomy Run [#48742413701](https://github.com/rexyll/RobotServoSystem/actions/runs/48742413701) success：Linux 87/87；macOS 84通过/3项Linux专用skip，两个job均成功。
- 研究游标56.256；V1.0冻结基线23/269不变，01.01进行中。


## 56.257 IN_PROGRESS checkpoint目录close错误与attempt恢复
- 新增正式CLI故障注入：有attempt_record的IN_PROGRESS checkpoint完成原子替换与父目录fsync后，目录fd真实关闭，再于close边界报告EIO。
- 验证CLI异常处理器的后续checkpoint补写成功、结果暂不发布、flock释放；关闭故障后重启复用已保存attempt，bootstrap_replicates_reused大于0，最终成功完成。
- FRACAS/Taxonomy Run [#48744545304](https://github.com/rexyll/RobotServoSystem/actions/runs/48744545304) success：Linux 88/88；macOS 85通过/3项Linux专用skip，两个job均成功。
- 研究游标56.257；V1.0冻结基线23/269不变，01.01进行中。


## 56.258 IN_PROGRESS checkpoint临时文件fsync失败恢复
- 新增CLI故障注入：进度checkpoint临时JSON含有效attempt后、os.replace前，临时文件fd的os.fsync注入EIO。
- 验证临时文件清理、异常处理器补写attempt、result未发布、flock释放；重启后复用attempt并完成结果，resume_count=1、bootstrap_replicates_reused>0。
- FRACAS/Taxonomy Run [#48756897583](https://github.com/rexyll/RobotServoSystem/actions/runs/48756897583)：Linux validate job [149886548704](https://github.com/rexyll/RobotServoSystem/actions/runs/48756897583/job/149886548704) success，checkpoint/CLI专项89/89通过；macOS portability job [149886549085](https://github.com/rexyll/RobotServoSystem/actions/runs/48756897583/job/149886549085) success，专项89项中86项通过、3项Linux专用进程控制测试按设计skip。新增临时文件fsync故障测试两平台均为ok；macOS原生目录同步探测、F_FULLFSYNC smoke和4 KiB benchmark成功，artifact [16508161745](https://github.com/rexyll/RobotServoSystem/actions/runs/48756897583/artifacts/16508161745)已上传。
- 研究游标56.258；V1.0冻结基线23/269不变，01.01进行中。


## 56.261 checkpoint临时文件清理失败异常链与残留可观测性
- 新增单元测试：checkpoint候选文件同步失败EIO后，finally临时文件清理再失败EACCES；验证传播清理异常、原始EIO保留在异常上下文、旧checkpoint不变且临时文件残留可见。
- 撤销故障注入并清理残留后，旧checkpoint仍可正常加载；未修改生产运行时或checkpoint Schema。
- 研究报告、CSV和Mermaid已归档至01.01及对应resources目录。
- 测试提交：`ab1b3357bb44183a2219de04dde49a5e014555a7`；CI待确认。
- 研究游标56.261；V1.0冻结基线23/269不变，01.01进行中。


## 56.262 checkpoint写入期间硬链接别名竞态防护
- 新增测试：在候选checkpoint临时文件同步期间为原checkpoint创建硬链接，验证os.replace前的二次单链接检查拒绝提交、旧checkpoint字节不变、临时文件清理且原checkpoint可恢复。
- 研究报告、CSV和Mermaid已归档至01.01及对应resources目录。
- 测试提交：`c614b396119b41d05a317ce641bbe4693fa002f2`；CI待确认。
- 研究游标56.262；V1.0冻结基线23/269不变，01.01进行中。


## 56.263 checkpoint原子保存期间目标inode替换检测
- 保存开始时记录目标文件设备号与inode；临时文件同步后再次检查单链接约束并比较目标身份，若目标路径已被替换则拒绝原子替换并清理临时文件。
- 新增确定性测试覆盖目标inode在临时文件同步期间被替换，验证旧文件与外部替换内容保留。
- 修复提交：af481cbd70f118e1da1df31b16b78b008ff04c0f。
- FRACAS/Taxonomy Run [#48836634345](https://github.com/rexyll/RobotServoSystem/actions/runs/48836634345) success：Linux validate与macOS portability两个job均成功，checkpoint专项及macOS目录同步/F_FULLFSYNC恢复验证通过。
- 该检查不能消除身份比较与os.replace之间剩余TOCTOU窗口；CI不代表敌对多进程压力、物理掉电、设备缓存持久性、NFS/SMB、HIL或伺服实机验证。
- 研究游标56.263；V1.0冻结基线23/269不变，01.01进行中，01.02未启动。


## 56.264 checkpoint父目录重命名竞态
- 新增确定性回归测试，覆盖临时文件同步后父目录被重命名且原路径重新创建的情况。目标inode检测拒绝提交，但基于原路径字符串的finally清理可能在新目录查找临时文件，导致旧目录残留孤立临时文件。
- 测试提交：`a293d32d804c245c4e48f548aebb8c5b3a350ff2`；报告、CSV、Mermaid已归档。
- 暂不修改生产实现；后续评估固定目录对象身份和相对目录描述符操作的跨平台可行性。CI待确认。
- 研究游标56.264；V1.0冻结基线23/269不变，01.01进行中，01.02未启动。
## 最新研究进度：56.265 checkpoint目录描述符跨平台能力
- 56.264父目录重命名竞态测试已在两次Linux/macOS CI运行中成功执行；测试确认目标inode检查拒绝提交，但临时文件仍可能残留在被移动的旧目录。
- 56.265新增Python dir_fd能力探针与Linux/macOS/Windows CI覆盖，评估相对目录描述符操作的跨平台边界；Windows标准库不支持dir_fd参数，不能宣称与POSIX具有相同保护。
- 研究报告、CSV能力矩阵、Mermaid流程图已归档；56.265首轮CI Run [48839982068](https://github.com/rexyll/RobotServoSystem/actions/runs/48839982068)：Linux validate success（checkpoint专项95/95），Linux os.rename/os.replace实际dir_fd覆盖探针成功；Windows探针success但标准库dir_fd能力不可用，macOS作业仍排队。生产checkpoint实现尚未修改。
- 当前研究游标56.265；01.01进行中，01.02未启动；V1.0冻结基线23/269不变。

## 56.266 checkpoint目录描述符方案三平台实测
- GitHub Actions Run [48839982068](https://github.com/rexyll/RobotServoSystem/actions/runs/48839982068) 的 Linux validate、macOS checkpoint portability、Windows dir_fd capability probe 三个 job 全部成功。
- Linux 与 macOS（macOS 26.7.2 arm64，Python 3.15.2）实际完成 dirfd open/stat/rename 覆盖/unlink 和 `os.replace(src_dir_fd, dst_dir_fd)` 覆盖；但 `os.replace` 未出现在 `os.supports_dir_fd` 集合中。Windows Server 2025 AMD64 的标准库 dir_fd 能力组不可用，按预期报告而非失败。
- 结论：进入 POSIX dirfd 原型阶段；Windows 暂保留路径实现并明确较弱保证，Win32 原生句柄另行评估。本轮未修改生产 checkpoint 实现，未声称消除目标 basename TOCTOU。
- 研究报告：`01_基础知识与术语/01.01_补充研究_56.266_checkpoint目录描述符方案的三平台实测结果与边界.md`；CSV 与 Mermaid 见对应 resources 目录。


## 56.267 POSIX checkpoint目录描述符原型
- 新增独立原型测试脚本 `01_基础知识与术语/resources/tools/test_servo_checkpoint_dirfd_prototype.py`，不修改生产checkpoint实现。
- 测试覆盖父目录重命名后通过原目录FD清理临时文件，以及目标basename被竞争替换后dirfd replace仍会覆盖当前目标的反例。
- 新增Linux/macOS GitHub Actions workflow：`.github/workflows/servo-checkpoint-dirfd-prototype.yml`。本次提交后尚未取得该workflow运行结果，CI状态pending。
- 研究报告、CSV和Mermaid流程图已归档；研究游标56.267，V1.0冻结基线23/269不变，01.01进行中。


## 56.268 POSIX checkpoint dirfd异常路径与FD关闭边界
- 将独立POSIX dirfd原型扩展到临时文件创建、写入、fsync、replace、unlink和FD关闭异常，并验证正常保存闭环；生产checkpoint实现未修改。
- 修正专用workflow中的矩阵表达式转义后，Run [48930316938](https://github.com/rexyll/RobotServoSystem/actions/runs/48930316938) 的Linux与macOS job均success，每个平台9/9测试通过。
- 清理unlink失败时清理错误可见、原始写入错误保留在异常上下文；close异常路径通过真实close后注入错误验证不重试。该close注入不等价于所有内核close失败/EINTR语义。
- dirfd固定父目录对象并支持可靠定位同一目录中的临时文件，但不提供目标basename compare-and-swap；尚未证明目录持久性、掉电恢复、网络文件系统或HIL/实机行为。
- 研究报告、CSV与Mermaid流程图归档于01_基础知识与术语及对应resources目录。


## 56.269 checkpoint目标basename竞态与sidecar锁协调原型
- 对比Linux `renameat2`、macOS `renameatx_np`、Windows `ReplaceFileW`及各平台文件锁原语；没有找到可直接按预期inode/File ID执行条件替换的通用原子rename参数。
- 审查生产代码：POSIX CLI已通过持久 `.lock` sidecar + `flock(LOCK_EX)`覆盖完整checkpoint生命周期，并在锁获取前后检查sidecar路径与FD身份；Windows因无POSIX fcntl当前明确不支持持久checkpoint。
- 新增独立POSIX多进程原型：同一sidecar锁串行化协作写入、持锁进程终止后锁释放、删除重建sidecar导致锁身份分裂、绕过advisory lock的外部writer仍能替换目标。
- 专项CI Run [48932312421](https://github.com/rexyll/RobotServoSystem/actions/runs/48932312421)：Linux 12/12、macOS 12/12，两个job均success。
- 结论：现有锁协议足以协调遵守协议的POSIX CLI参与者；必须保持sidecar稳定不删除。对绕过锁的外部写入者仍无目标basename CAS；应依靠目录权限/受控写入服务或改变存储架构，不得将advisory lock视为强制安全边界。
- 报告、平台矩阵CSV和Mermaid已归档于01_基础知识与术语及resources。生产checkpoint代码、Schema、durability policy、flock实现与算法均未修改。


## 56.270 checkpoint sidecar符号链接、硬链接与路径替换威胁模型
- 审查生产 `_checkpoint_lock`：末端sidecar符号链接在平台暴露`O_NOFOLLOW`时会被拒绝；但锁文件身份校验未检查`st_nlink`。若sidecar预先为其他可写文件的硬链接，后续`fchmod(0600)`、`ftruncate(0)`和锁元数据写入会改变该别名文件的权限与内容。已在独立原型中复现，未修改生产实现。
- 候选保护原型要求sidecar为普通文件、`st_nlink==1`，FD与目录项身份一致，并在获取锁后复查；覆盖open后/锁后路径替换、最终身份检查至返回之间的窗口，以及父目录symlink重定向。
- 最终路径替换测试证明：攻击者若有父目录写权限，可在最后身份检查后替换sidecar，使新旧inode分别被独占锁定；有限次stat检查不能消除该窗口，父目录写权限必须纳入信任边界。
- Linux/macOS最终专项 Run [48934722878](https://github.com/rexyll/RobotServoSystem/actions/runs/48934722878) 两个job均success：Linux 21项总计、19项通过/2项macOS专用skip；macOS 21项总计、20项通过/1项O_UNIQUE因Python未暴露常量而skip。macOS `O_NOFOLLOW_ANY`探针实际通过。
- 平台资料：Linux `openat2(RESOLVE_NO_SYMLINKS)`可约束全路径；macOS 26.7文档列出`O_NOFOLLOW_ANY`和`O_UNIQUE`，但本次Python运行时未暴露O_UNIQUE；Windows可用`FILE_FLAG_OPEN_REPARSE_POINT`、`GetFileInformationByHandle`和链接数/文件ID信息规划原生实现，未实测。
- 报告、CSV、Mermaid和来源登记已归档；生产checkpoint代码、Schema、durability policy、flock生命周期与算法未修改。
- 后续：先评审生产 sidecar 硬链接风险与父目录权限策略，明确威胁模型；用户授权前不直接修改生产checkpoint实现。


## 56.271 checkpoint sidecar生产修复方案评审
- 形成POSIX候选策略：固定父目录FD；父目录owner为effective UID并拒绝group/other写权限；相对打开sidecar；在任何fchmod/ftruncate/metadata write前验证普通文件、owner、st_nlink==1及FD/目录项身份；获取flock后再次验证；锁全生命周期不删除sidecar。
- 证明策略边界：同UID进程仍可在最后链接数检查后建立硬链接并修改alias；同UID/root攻击者需账户隔离、沙箱或受控服务，不能靠有限次stat检查解决。
- Windows方案单独规划：CreateFileW reparse-point检查、GetFileInformationByHandle链接数和文件ID、DACL、share mode不授予FILE_SHARE_DELETE、LockFileEx字节范围锁；尚未编码/实测，当前生产仍拒绝Windows checkpoint。
- 新增候选父目录策略与同UID竞态测试；专用Run [48936001740](https://github.com/rexyll/RobotServoSystem/actions/runs/48936001740)：Linux 26项总计、24项通过/2项macOS专用skip；macOS 26项总计、25项通过/1项O_UNIQUE因Python未暴露常量skip，两个job均success。
- 研究报告、CSV、Mermaid与SRC-01-1100至1105来源登记已归档。生产checkpoint代码、Schema、durability policy、flock生命周期与算法均未修改。


## 56.272 checkpoint sidecar影响面盘点与兼容迁移
- 审查生产锁实现、正式checkpoint测试与lock metadata v1 Schema：内核flock是互斥状态权威，metadata JSON为诊断记录；生产恢复路径不读取sidecar JSON，但正式测试校验v1六字段并使用PID观察CLI owner，因此本轮保持metadata v1不变。
- 正式测试已覆盖sidecar 0644收紧至0600、过期诊断文本覆盖、symlink拒绝、FD/path inode替换检测和锁异常释放；生产实现尚未检查sidecar owner、st_nlink及父目录owner/mode。56.270/56.271候选保护仍仅在独立原型中。
- 未取得用户部署主机的sidecar owner/mode/link-count分布、目录权限/ACL或文件系统类型。不得以GitHub runner临时目录推断用户历史分布，也不宣称仓库外部metadata消费者不存在。
- 兼容策略：先只读审计；对不合规目录由部署者选择effective UID拥有的私有目录；停写、获取旧锁、字节级复制checkpoint并校验SHA-256，再用正式CLI验证恢复。禁止自动chmod/chown、自动搬迁checkpoint或unlink旧sidecar。
- 专题报告：`01_基础知识与术语/01.01_补充研究_56.272_checkpoint_sidecar影响面盘点与兼容迁移.md`；CSV与Mermaid归档于本章resources。来源SRC-01-1106至1107登记在`resources/sources.md`。
- 复核56.271 POSIX原型Run [48936001740](https://github.com/rexyll/RobotServoSystem/actions/runs/48936001740)：Linux 24项实际通过/2项平台skip；macOS 25项实际通过/1项O_UNIQUE skip；两job均success。该结果只验证独立原型，不等同生产实现已修复。
- 本轮未修改生产checkpoint代码、checkpoint v2、lock metadata v1、durability policy、flock生命周期或CLI；未运行生产checkpoint完整回归套件。下一步56.273：形成最小生产补丁与正式集成测试方案，并保持Windows原生实现单独验收。


## 56.273 checkpoint sidecar最小生产修复与正式回归
- POSIX生产锁路径现固定父目录FD并相对打开sidecar；父目录必须由effective UID拥有且不允许group/other写入；sidecar要求普通文件、owner匹配、st_nlink==1且FD/目录项身份一致；flock后复查checkpoint hard-link状态。任何chmod、truncate或metadata写入前执行对象验证。
- metadata v1六字段、checkpoint v2、flock生命周期、durability policy、算法与CLI参数保持不变；sidecar解锁后仍保留，不删除/重建。
- 正式测试新增sidecar硬链接别名拒绝、0777父目录拒绝、父目录owner不匹配、sidecar owner不匹配，并将0755父目录纳入metadata/lock成功回归。旧sidecar 0644收紧至0600、stale metadata覆盖、symlink拒绝、inode替换、异常释放与并发互斥等既有测试继续通过。
- 最终CI Run [48938280189](https://github.com/rexyll/RobotServoSystem/actions/runs/48938280189)：Linux validate 51/51 steps success，checkpoint专项99/99；macOS portability 12/12 steps success，checkpoint专项99项、3项Linux专属测试skip，F_FULLFSYNC smoke与benchmark artifact上传成功；Windows dir_fd能力探针7/7 steps success。
- CI初次暴露macOS的os.supports_dir_fd集合不完整反映实际dir_fd支持、flock后漏掉checkpoint hard-link二次复核，以及CI smoke直接使用root-owned /tmp。均已修正：实际调用dir_fd接口、恢复post-flock检查、Linux与macOS smoke使用私有临时目录。最终结果仅采用Run 48938280189。
- 生产实现、测试、workflow提交：f1c75c26fdab4a88862781c962023d1afc9b900f、9a0cdbf92e2a5383f1c70c915c2d9c5ea9b4ad25、fb75dc0efc64691d349cf7710982f2a873e27d6a、d45930da545695da74d98a64fe6e6661fbf0f765、b4cd9b6bab0cc848b6499bd92ae3831fcb60438c。
- 报告：01_基础知识与术语/01.01_补充研究_56.273_checkpoint_sidecar最小生产修复与正式回归.md；CSV/Mermaid归档于resources；来源SRC-01-1108至1109登记在resources/sources.md。
- 边界：sidecar使用dirfd相对打开与身份核验，但checkpoint load/temp/replace仍部分路径式；父目录上级路径替换、全路径symlink、ACL、NFS/SMB和同UID/root恶意主体仍未解决。Windows原生CreateFileW/LockFileEx方案未实现，仍保持无fcntl时拒绝持久checkpoint。
- V1.0冻结基线23/269不变；01.01继续进行中，01.02未启动；研究游标56.273。下一步56.274评估checkpoint读写/原子替换全流程dirfd化及父目录上级重命名竞态。


## 56.274 checkpoint全流程dirfd化与父目录rename竞态
- POSIX checkpoint CLI现在从sidecar锁上下文持有并使用同一个父目录FD；checkpoint读取用相对nofollow stat/open并复核FD/目录项身份；临时文件通过dirfd相对O_EXCL创建；原子replace、目录fsync/F_FULLFSYNC和finally unlink均在同一目录FD对象上执行。
- 保存过程中复核父目录规范路径仍指向pinned directory FD，且checkpoint basename仍为初始regular/single-link inode；目录rename/recreate发生在temp fsync期间时，生产路径在replace前fail closed，通过原FD清理temp，旧checkpoint字节不变，replacement目录保持空。
- 新增正式生产测试 `test_atomic_checkpoint_dirfd_parent_rename_during_sync_aborts_and_cleans_original_temp`；独立POSIX原型增加“rename后dirfd replace仍落在原目录对象”的对照测试。
- 最终生产CI Run [48939404652](https://github.com/rexyll/RobotServoSystem/actions/runs/48939404652)：Linux validate 51/51 steps success，checkpoint专项100/100；macOS portability 12/12 steps success，checkpoint专项100项/97通过/3项Linux专属skip，F_FULLFSYNC smoke与benchmark artifact成功；Windows dir_fd probe 7/7 steps success（仅能力探针）。
- 独立dirfd prototype Run [48939697285](https://github.com/rexyll/RobotServoSystem/actions/runs/48939697285)：Linux与macOS两个job均7/7 steps success。首轮prototype因缺少stat导入失败，补齐后以本Run作为验收依据。
- 目录同步改为dup pinned parent FD、同步并关闭副本，保证目录sync/close故障在CLI输出发布前可见；原始pinned FD保持到锁上下文结束。metadata v1、checkpoint v2、flock、durability policy、算法和CLI参数保持不变。
- 报告：`01_基础知识与术语/01.01_补充研究_56.274_checkpoint全流程dirfd化与父目录rename竞态.md`；CSV：`resources/datasets/servo-checkpoint-dirfd-migration-56-274.csv`；Mermaid：`resources/diagrams/servo-checkpoint-dirfd-migration-56-274.mmd`；来源SRC-01-1110至1111登记在`resources/sources.md`。
- 边界：同一basename replace仍不提供target inode CAS；最后身份检查之后的不合作writer仍可替换target；父目录rename若发生在最后复核之后，操作仍锚定原目录对象，但replace可能已在displaced目录可见并随后报告路径身份变化。CLI输出文件仍为独立路径式实现；无parent_dir_fd的内部helper兼容分支保留。复杂ACL、NFS/SMB、sameUID/root威胁、Windows原生锁及HIL/实机均未覆盖。
- V1.0冻结基线23/269不变；01.01继续进行中，01.02未启动；研究游标56.274。下一步56.275评估target basename最后检查至replace之间的竞态/输出文件路径绑定，并继续评估Windows原生句柄锁。


## 56.275 checkpoint目标basename竞态与父目录最终检查后rename验证
- 状态：两个“最后身份检查之后”竞态已加入正式checkpoint回归并通过Linux/macOS CI；本轮不修改生产保存算法。
- 新测试 `test_atomic_checkpoint_dirfd_last_target_stat_is_not_compare_and_swap`：在最后target stat之后、os.replace之前模拟绕过sidecar flock的writer改名原checkpoint并创建竞争basename；dirfd replace继续覆盖当前basename，证明inode预检不是CAS。
- 新测试 `test_atomic_checkpoint_dirfd_parent_rename_after_final_check_commits_to_displaced_directory_then_reports_error`：在最后父目录路径/target检查后rename原父目录并重建原路径；相对dirfd replace在displaced原目录对象提交checkpoint，目录同步后post-check检测路径身份变化并抛RuntimeError。异常并不代表未提交，必须先定位原目录对象/检查checkpoint后再恢复，不能盲目重试。
- 平台API核对：Linux `renameat2(RENAME_NOREPLACE)`仅拒绝已存在目标、`RENAME_EXCHANGE`交换目录项；macOS `RENAME_EXCL`检查目标是否存在、`RENAME_SWAP`交换目录项且依赖卷支持；Windows `ReplaceFileW`按文件名替换且未提供预期旧File ID条件。没有可直接代替跨平台target inode CAS的原子rename选项。SRC-01-1112至1114登记于`resources/sources.md`。
- CI Run [48940397505](https://github.com/rexyll/RobotServoSystem/actions/runs/48940397505)：Linux validate [150523688821](https://github.com/rexyll/RobotServoSystem/actions/runs/48940397505/job/150523688821) success，51/51 workflow steps，checkpoint测试102/102；macOS portability [150523688936](https://github.com/rexyll/RobotServoSystem/actions/runs/48940397505/job/150523688936) success，12/12 steps，checkpoint测试102项/99通过/3项Linux专属skip，F_FULLFSYNC smoke、benchmark和artifact成功；Windows dir_fd probe [150523688972](https://github.com/rexyll/RobotServoSystem/actions/runs/48940397505/job/150523688972) success，7/7（仅能力探针）。
- 测试提交：`e3109f2ea8a8ee46f5eb2d4773276fc149455d91`；测试注入清理：`86b7f4c969be4a43be0402f32ed9498542138c55`。报告：`01_基础知识与术语/01.01_补充研究_56.275_checkpoint目标basename竞态与父目录最终检查后rename.md`；CSV：`resources/datasets/servo-checkpoint-basename-race-56-275.csv`；Mermaid：`resources/diagrams/servo-checkpoint-basename-race-56-275.mmd`。
- 保持不变：checkpoint v2、lock metadata v1及Schema、flock协议、durability policy、CLI参数、算法和V1.0冻结基线23/269。所有变更继续直接进入main，没有新建分支。
- 边界：advisory flock只协调合作writer；dirfd避免操作漂移到重建后的目录，但不能阻止basename最后检查后被换；父目录最后检查后rename可能造成“数据已在displaced目录提交但CLI返回错误”。CLI `_write_output_atomic`仍是独立路径式实现；Windows原生CreateFileW/LockFileEx尚未实现；ACL、NFS/SMB、跨主机和同UID/root对抗均未覆盖。
- 当前研究游标56.275；V1.0冻结基线23/269不变；01.01进行中，01.02未启动。
- 下一步56.276：将CLI output atomic write迁移到固定父目录FD并补充rename/recreate及target竞态回归；继续Windows原生句柄锁、reparse point、File ID、DACL和share mode设计/实测。


## 56.276 CLI输出原子发布dirfd迁移与Windows句柄设计
- POSIX _write_output_atomic迁移到pinned parent-directory FD；临时文件创建、write/fsync、身份检查、replace、目录同步和异常清理均相对同一个目录FD执行。
- 增加父目录rename/recreate与目标basename检查前/后竞态测试。目标stat不是CAS；最后检查后仍可能发生不合作writer替换；父目录最终检查后rename可能在displaced目录提交后返回路径变化错误。
- Windows设计研究新增SetFileInformationByHandle(FileRenameInfo) + FILE_RENAME_INFO.RootDirectory相对目录HANDLE rename候选；结合CreateFileW/reparse、FileId/link count、LockFileEx、DACL和share mode。Windows原生路径尚未实现或测试。
- 报告和CSV/Mermaid/API摘要见01_基础知识与术语。最终代码/测试验收Run #48942195483成功；Windows dir_fd probe只表示标准库能力探针通过。
- V1.0 23/269冻结基线、checkpoint/lock Schema与协议、算法和CLI参数不变；main分支持续迭代，未创建新分支。
- 当前研究游标56.276。下一步56.277：Windows原生HANDLE锁和目录句柄相对rename PoC及Windows CI验收。

- 最终代码/测试验收Run [48942195483](https://github.com/rexyll/RobotServoSystem/actions/runs/48942195483) success：Linux 51/51 steps、checkpoint/CLI 106/106；macOS 12/12 steps、专项106项中103通过/3项Linux专属skip；Windows 7/7 steps仅Python标准库dir_fd能力探针，不是原生Win32 HANDLE测试。


## 56.277 Win32 HANDLE原型与POSIX祖先路径符号链接边界
- POSIX逐级目录FD原型在Linux/macOS通过：每个祖先分量相对父FD使用O_DIRECTORY|O_NOFOLLOW打开，可拒绝静态和解析期间注入的中间symlink。对照实验也复现了当前生产输出writer在Path.resolve与最终parent open之间的祖先symlink重定向窗口；本轮未改生产代码。
- Windows Win32 HANDLE原型通过FileId/link count、DACL、LockFileEx、FILE_SHARE_DELETE禁用、reparse tag等测试。FileRenameInfo绝对路径控制组成功；非空RootDirectory+相对basename在hosted Windows runner返回ERROR_INVALID_PARAMETER(87)，与Win32文档表述存在待诊断差异，不能据此说API不支持。移动仍打开的目录HANDLE测试因ERROR_ACCESS_DENIED(5)跳过。
- 报告/CSV/Mermaid与Windows/POSIX API摘要归档于01_基础知识与术语。最终CI Run [48951137724](https://github.com/rexyll/RobotServoSystem/actions/runs/48951137724)三个job全部success。
- V1.0 23/269基线、Schema、flock/durability与CLI参数不变；所有修改只进入main。
- 当前研究游标56.277。下一步56.278：Windows RootDirectory错误87诊断，以及POSIX逐级parent dirfd打开最小生产补丁评审。


## 56.278 POSIX逐组件dirfd生产加固与Win32 rename错误87诊断
- POSIX CLI输出目录改为从`/`开始逐组件打开，每个路径组件相对已固定父目录FD使用`O_DIRECTORY | O_NOFOLLOW`；生产竞态测试验证resolve之后祖先被换为symlink时中止发布，不会把结果写到redirected目录。
- Linux与macOS专项CI均通过：祖先路径回归4/4，正式checkpoint/CLI测试各107项通过（macOS 3项Linux专属skip）；POSIX dirfd原型各27项，平台专属skip单列。
- Windows Server 2025/NTFS诊断：NULL RootDirectory绝对路径控制组和当前目录相对basename成功；非空目录HANDLE+相对basename在四种访问/打开变体下仍返回ERROR_INVALID_PARAMETER(87)。FILE_RENAME_INFO结构偏移和完整缓冲区信息已记录；87原因未确认，也不能据此说Win32不支持该形式。
- 报告、CSV、Mermaid、POSIX/Windows摘要归档于`01_基础知识与术语`；来源SRC-01-1131至1132已登记。专项CI Run [48962004152](https://github.com/rexyll/RobotServoSystem/actions/runs/48962004152)三个job全部success。
- 保持V1.0 23/269冻结基线、checkpoint/lock Schema与协议、durability、算法及CLI参数不变；只在main提交，无新分支。
- 当前研究游标56.278。下一步56.279：使用Windows SDK原生C/C++对照程序诊断RootDirectory相对rename的87；并评估POSIX resolve自身竞态与可信路径锚点策略。


## 56.279 Win32原生FILE_RENAME_INFO对照（进行中）
- 新增MSVC/Windows SDK原生C++ `FILE_RENAME_INFO`探针；跨目录相对basename + 非空目标目录HANDLE在Windows Server 2025 build26100 / NTFS仍返回ERROR_INVALID_PARAMETER(87)，追加UTF-16 NUL不改变结果，说明问题不只是ctypes封装，但根因未定位。
- 绝对路径+NULL RootDirectory控制组成功；同目录NULL-root no-NUL结果不稳定，NUL variant返回TRUE。探针及日志保留在resources。
- POSIX `Path.resolve(strict=False)`仍先于逐组件dirfd遍历；resolve阶段并发竞态和可信根目录策略尚待研究，本轮不扩大生产安全声明。
- CI Run [48967921163](https://github.com/rexyll/RobotServoSystem/actions/runs/48967921163)三个job全部success：Linux/macOS正式checkpoint/CLI 107项（Linux全通过，macOS 3项Linux专属skip）、祖先路径4/4；Windows原生C++探针编译执行成功。
- 详细报告、CSV、Mermaid、网页摘要和SRC-01-1133至1135已登记。V1.0 23/269冻结基线、checkpoint/lock协议与Schema、flock、durability、算法和CLI参数均不变；只使用main，不建分支，不迁移MotionControlAlgorithms。
- 56.279继续进行：下一步稳定同目录NUL A/B、ProcMon/WinDbg诊断和POSIX可信root路径策略。

## 56.279 Win32原生FILE_RENAME_INFO严格对照
- Native C++ probe now records immediate API error, source HANDLE final path, target absolute-path visibility, File ID identity, CWD restoration and cleanup separately.
- Valid NUL-terminated cases: NULL RootDirectory same-directory rename and absolute-path control succeed; same-directory and cross-directory non-NULL RootDirectory HANDLE cases return ERROR_INVALID_PARAMETER(87) on Windows Server 2025 build 26100 / NTFS. Root cause remains unresolved; this does not establish that the documented API form is unsupported.
- Win32 FILE_RENAME_INFO documentation has two phrasings: FileNameLength says a terminating NUL is not required, while FileName[1] is described as NUL-terminated. The probe retains no-NUL and NUL cases as measured variants; no-NUL is not pre-classified as invalid.
- Specialized cross-platform run [48969369830](https://github.com/rexyll/RobotServoSystem/actions/runs/48969369830) passed on Linux, macOS and Windows; broad validation run [48969369752](https://github.com/rexyll/RobotServoSystem/actions/runs/48969369752) passed.
- Follow-up CSV, Mermaid flow and evidence summary are archived under 01_基础知识与术语/resources.
- 56.279 remains in progress pending local ProcMon/WinDbg evidence and product decisions for the POSIX trusted-root FD interface.


## 56.279 WDK RootDirectory access-mask matrix
- Microsoft WDK describes same-directory simple rename as RootDirectory=NULL and recommends FILE_TRAVERSE | FILE_READ_ATTRIBUTES on a cross-directory RootDirectory handle.
- Native C++ probe tested four target-directory access masks (0xA0, 0x200A0, 0xA2, 0x200A2) with identical cross-directory basename, FileNameLength, buffer, source HANDLE and share modes. All returned ERROR_INVALID_PARAMETER(87); target remained absent and source HANDLE identity/path remained unchanged.
- This does not support the hypothesis that excessive target-directory HANDLE access is the sole cause of 87. No ProcMon/WinDbg/NTSTATUS evidence yet.
- Run [48979796885](https://github.com/rexyll/RobotServoSystem/actions/runs/48979796885) and validation Run [48979796894](https://github.com/rexyll/RobotServoSystem/actions/runs/48979796894) passed.
- Dataset and summary archived under 01_基础知识与术语/resources; source SRC-01-1140.
- The Win32 FileNameLength / FileName NUL wording is recorded as a documentation tension; no-NUL results are observations, not proof of invalid input.

## 56.279 Win32 FileRenameInfoEx诊断对照（CI待回收）
- 根据Microsoft公开Win32信息类枚举，原生C++探针新增FileRenameInfoEx扩展类与legacy FileRenameInfo对照。
- 两个跨目录case使用同一basename、相同RootDirectory目标目录HANDLE及WDK最小权限0xA0、相同source/target handle与sharing flags、相同FileNameLength=88 bytes和110-byte缓冲区；扩展类Flags=0，legacy ReplaceIfExists=FALSE。唯一变量是Win32信息类。
- 代码提交：02529883c7ce76cf7b4e11ca7ea2428726ed16d6。专项Run [48980896735](https://github.com/rexyll/RobotServoSystem/actions/runs/48980896735)和总体验证Run [48980896788](https://github.com/rexyll/RobotServoSystem/actions/runs/48980896788)均success；Windows native C++ job success。
- 官方依据：Microsoft Learn FILE_INFO_BY_HANDLE_CLASS、MS-FSCC FileRenameInformationEx；来源登记补充于章节source register。
- 生产writer、checkpoint/锁协议及POSIX可信root设计均未因此改变；底层错误87原因仍未定位。

- Windows Server 2025 build 26100 / NTFS实际运行中，legacy FileRenameInfo(3)与FileRenameInfoEx(22, Flags=0)跨目录RootDirectory case均返回FALSE/87；basename、0xA0目录HANDLE权限、88-byte FileNameLength、110-byte NUL-terminated buffer相同。目标不存在，source File ID/HANDLE最终路径保持，cleanup成功。扩展类未绕过错误87。
- 数据集与方法摘要已归档到resources/datasets/win32-file-renameinfo-class-ab-56-279.csv和resources/webpages/windows-file-renameinfo-class-ab-56-279.md。根因未定位；尚无本机ProcMon/WinDbg或底层NTSTATUS。


## 56.279 Win32 / Native rename 状态差异诊断
- 在同一source HANDLE、目标目录HANDLE、同一缓冲区和长度上，Win32 SetFileInformationByHandle的FileRenameInfo(3)和FileRenameInfoEx(22)均返回FALSE/87；紧接着的ntdll!NtSetInformationFile相应Native class 10与65均返回NTSTATUS=0、IO_STATUS_BLOCK.Status=0，且实际完成rename，目标File ID与原source一致。
- 这将研究收敛到Win32调用路径与Native system-service路径之间的校验/封送/信息类映射差异；未取得API内部trace，因此不宣称已定位具体wrapper字段或内部函数。Native调用仅作诊断，不进入生产路径。
- 专项Run [48981370282](https://github.com/rexyll/RobotServoSystem/actions/runs/48981370282)与总体验证Run [48981370287](https://github.com/rexyll/RobotServoSystem/actions/runs/48981370287)均success。数据和方法见resources/datasets/win32-ntsetinformationfile-status-diagnostic-56-279.csv及resources/webpages/windows-native-ntstatus-diagnostic-56-279.md。
- 仍需本机WinDbg/ProcMon参数跟踪，验证用户部署环境；不修改POSIX writer、checkpoint/lock协议、durability或CLI。


## 56.279 目录 HANDLE 自身重命名后的复用与权限影响
- 独立Win10 build19045报告指出：目录自身rename后沿用旧HANDLE作下一层RootDirectory，Native class10可能返回STATUS_SHARING_VIOLATION；重开路径后成功。其PR #2截至2026-12-12仍未合并。
- 本仓库Server2025 build26100 / NTFS上，匹配对方profile后old self-renamed HANDLE与reopened HANDLE均成功；Server2022 build20348上旧/reopen两者均失败。后续2×2（在没有其它并发DELETE staging handle的前提下）显示RootDirectory自身含DELETE时失败；另一个并发实验进一步证明，即使RootDirectory自身不含DELETE，只要同目录对象上另一个DELETE-capable staging handle仍打开也会STATUS_SHARING_VIOLATION。关闭该staging handle后，同一个旧restricted RootDirectory handle无需重开即可成功。
- 两个Windows build的行为不同；该结果不能否定第三方Win10报告，也不推出统一reopen策略。数据见resources/datasets/win32-renamed-root-handle-lifecycle-56-279.csv及resources/datasets/win32-rootdirectory-delete-access-share-matrix-56-279.csv。


## 56.279 same-parent RootDirectory 0x81补充诊断
- 在Windows Server 2025 build26100 / NTFS上，same-parent非空RootDirectory、DesiredAccess=0x81（LIST_DIRECTORY|READ_ATTRIBUTES，无TRAVERSE）、source share READ、root share READ|WRITE、无显式NUL的相对basename，Win32 wrapper仍返回87；相同HANDLE/缓冲区经Native class10返回NTSTATUS0并完成rename，target/source File ID匹配。
- 因此当前runner中的87不能单独归因于RootDirectory缺少FILE_TRAVERSE。Microsoft Q&A答复指出Win32文档允许relative FileName配non-null RootDirectory且未排除same-parent；WDK Native DDI的NULL-root guidance不是Win32禁止条款，因此此case不是已确认契约违规。注意本次100-byte buffer短于WDK DDI长度说明4 bytes；仅记录为观察，不作为支持的长度契约。
- 数据与方法见resources/datasets/win32-same-parent-rootdirectory-access-0x81-56-279.csv和resources/webpages/windows-same-parent-rootdirectory-access-0x81-56-279.md；CI Run 48982896107与48982896164均success。


## 56.279 WDK缓冲区与Windows版本 DELETE access差异
- 跨目录RootDirectory case已补足WDK最小buffer：x64 `sizeof(FILE_RENAME_INFO)=24`、FileName offset20、name 88 bytes、buffer114 bytes；Server2022 build20348与Server2025 build26100上，Win32 legacy/Ex仍返回87，而同一buffer的Native class10/65均成功重命名，目标File ID与source匹配。因此之前少4 bytes不是87的充分解释。
- RootDirectory HANDLE DELETE access/share 2×2（无其它同目录DELETE staging HANDLE并发打开）：Server2022仅在当前DesiredAccess包含DELETE时STATUS_SHARING_VIOLATION，`FILE_SHARE_DELETE`单独开关无影响；Server2025四格success。后续独立并发实验显示，即使当前RootDirectory不含DELETE，另一个DELETE staging HANDLE未关闭时也会发生sharing violation。
- 这也修正先前目录HANDLE lifecycle解读：Server2022 old/reopen失败不等于self-renamed handle生命周期本身无效；同一目录对象上仍打开的DELETE-capable staging handle也是相关因素。第三方Win10 build19045报告仍需单独看待。
- 归档见`resources/datasets/win32-rootdirectory-crossdir-wdk-minimum-buffer-56-279.csv`、`resources/datasets/win32-rootdirectory-delete-access-share-matrix-56-279.csv`及相应webpages；CI Runs 48984773964/48984773900、48984833709/48984833683全部success。生产writer和Native API策略不变。


## 56.279 WinDbg本机采集步骤已准备
- 已新增x64 WinDbg user-mode脚本模板`resources/tools/windbg_rootdirectory_capture_commands.txt`与说明`resources/webpages/windbg-rootdirectory-api-boundary-capture-56-279.md`，用于对比KERNELBASE SetFileInformationByHandle入口、ntdll NtSetInformationFile入口及Native NTSTATUS/IO_STATUS_BLOCK。
- 该采集步骤尚未在用户本机Windows执行，当前没有本机trace；Native接口仍只作诊断，不进入生产路径。


## 56.279 WinDbg采集脚本
- WinDbg x64采集模板已按Microsoft官方语法校验：通过`$$<`逐行执行、`$$`注释、wrapper返回处`bp /1` one-shot断点，并按R9实际长度导出buffer。模板和说明见`resources/tools/windbg_rootdirectory_capture_commands.txt`、`resources/webpages/windbg-rootdirectory-api-boundary-capture-56-279.md`。
- 当前尚无用户本机WinDbg trace；该步骤仍待在本机Windows隔离探针上执行。


## 56.279 RootDirectory 并发 staging HANDLE 的第二个 Server 2022 失败条件
- 在Server2022 build20348 / NTFS上，同一目录对象同时持有一个带DELETE access的staging rename HANDLE和一个不带DELETE access的预打开RootDirectory HANDLE时，若staging HANDLE仍打开，nested rename也会STATUS_SHARING_VIOLATION；关闭staging HANDLE后，同一个旧RootDirectory HANDLE无需重开即可成功。按路径reopen同样成功。Server2025 build26100三个阶段均成功。
- 因此Server2022至少有两个相关触发条件：RootDirectory自身DesiredAccess含DELETE，或同一目录对象上另一个DELETE-capable staging HANDLE仍保持打开。此前DELETE/share 2×2结果是在没有其它staging DELETE handle并发保留时测试的，范围需这样理解。
- 另修正Native状态日志：负值NTSTATUS的IOSB raw字段不作为有效完成状态，non-pending时以调用返回值为准。数据与说明见`resources/datasets/win32-preopened-restricted-root-handle-concurrency-56-279.csv`和对应webpage；SRC-01-1157/1158。



## 56.279 RootDirectory DELETE/share矩阵
- Server 2022 build20348的reopened parent HANDLE 2×2显示：DesiredAccess含DELETE则失败，不含DELETE则成功；FILE_SHARE_DELETE单独加入不导致失败。Server 2025 build26100四种组合全部成功。
- 这是独立的版本差异，不解释primary跨目录Win32 ERROR87；WDK minimum access下该case仍是Win32 87、Native class10/65 success。数据见`01_基础知识与术语/resources/datasets/win32-rootdirectory-delete-share-2x2-56-279.csv`。

## 56.295 checkpoint 最大未持久化工作窗口与原子保存故障边界
- 对 interval=1/5/20/50/100，在第 k 条 progress callback 写入内存后、CLI 周期持久化 callback 运行前注入 BaseException；每档分别观测到 k 条已计算但未持久化 attempt，durable checkpoint 仍为初始化的 880 bytes / 0 attempts。
- 五档恢复均完成 176 条 attempt records，resume_count=1；最终 replicate-cache SHA-256 与不中断基线完全一致。176 次 recovery simulations 仅 k 条是未提交 attempt 重放，剩余 176-k 条属于此前未执行工作。
- 新增 partial temporary-file write EIO 回归，确认旧 checkpoint 保留、临时文件清理、原 checkpoint 可再次读取。
- Run 49059849031：Linux 110/110 checkpoint tests、interval helper 7/7、五档 benchmark 成功；macOS directory fsync portability 与 Windows dir_fd capability probe 均 success。
- 报告与数据：01_基础知识与术语/01.01_补充研究_56.295_checkpoint最大未持久化工作窗口与原子保存故障边界.md；resources/datasets/servo-checkpoint-max-window-recovery-56-295.csv；resources/diagrams/servo-checkpoint-max-window-failure-boundary-flow-56-295.mmd。
- 未修改生产 checkpoint protocol/schema/default interval；实验基于 synthetic input/hosted runner，不代表真实掉电或 HIL。


## 56.296 checkpoint 原子保存提交阶段故障矩阵
- 新增 production POSIX dir_fd 原子保存故障矩阵：正常控制组，以及临时文件创建、17-byte partial write、临时文件 fsync、os.replace、replace 后父目录 fsync 五种 EIO 注入。
- replace 前四种故障均保留旧 checkpoint 880 bytes 原始内容；新版本未可见，临时文件残留为 0，生产 loader 均可恢复。
- 父目录 fsync 注入发生在 replace 成功后：新 checkpoint 881 bytes 已经可见、integrity valid，loader 可重新加载；但目录项崩溃持久性尚未确认。不要将该异常解读成“没有提交”，也不要盲目从旧状态重试。
- 6/6 场景 integrity 和 resume 检查通过，临时文件残留均为 0。CI Run 49078835977：Linux checkpoint regression 110/110、interval helper 7/7、fault matrix success；macOS directory-fsync portability 和 Windows dir_fd capability probe 均 success。
- 报告 01_基础知识与术语/01.01_补充研究_56.296_checkpoint原子保存提交阶段故障矩阵.md；CSV 01_基础知识与术语/resources/datasets/servo-checkpoint-atomic-save-fault-matrix-56-296.csv；方法 resources/webpages/servo-checkpoint-atomic-save-fault-matrix-method-2026.md；流程 resources/diagrams/servo-checkpoint-atomic-save-fault-matrix-56-296.mmd。
- 实验只覆盖 GitHub-hosted runner POSIX dir_fd 本地文件系统上的 userspace EIO，不是 SIGKILL、真实断电或 NFS/SMB/Windows 原生 HANDLE 验证；生产协议、schema、默认 interval 和 V1.0 23/269 冻结基线均未改变。


## 56.297 checkpoint replace 后异常状态识别与 CLI 恢复语义
- 强化完成 checkpoint 的目录 fsync EIO 回归：首个 CLI 在 replace 后返回非零，但目标 basename 已可见为 COMPLETED，输出文件尚未发布。
- 第二个独立 Python 进程在锁保护下重新加载 checkpoint；新增完整 replicate_cache 相等、attempt record 数量不变、bootstrap cache reuse 指标为正的断言，验证已完成工作不被重复追加。
- 恢复后的最终 checkpoint 为 COMPLETED、resume_count=1，结果 JSON 成功发布。该验证区分进程退出状态、可见提交与目录项崩溃持久性；不把 userspace EIO 当作真实掉电证据。
- 报告：`01_基础知识与术语/01.01_补充研究_56.297_checkpoint提交后异常状态识别与CLI恢复语义.md`；数据：`01_基础知识与术语/resources/datasets/servo-checkpoint-post-replace-cli-recovery-56-297.csv`。

- 56.297 CI 已通过：Run 49079802078，Linux checkpoint suite 110/110，新增 post-replace EIO fresh-process recovery test 为 `ok`；macOS directory-fsync portability 与 Windows dir_fd capability probe 均 success。跨平台 dir_fd prototype Run 49079802063 的四个 jobs 全部 success。


## 56.298 checkpoint 完成后结果文件发布故障与跨进程重试
- 强化 POSIX CLI 输出父目录 fsync EIO 注入：首次 CLI 非零退出时，结果 JSON 已通过 replace 可见，checkpoint 为 COMPLETED / resume_count=0。
- 第二个独立 CLI 进程通过 completed checkpoint 恢复并重新发布结果；最终 resume_count=1，业务结果稳定投影一致。
- 新增断言确认完整 replicate_cache 相等、attempt record 数量保持、retry 不执行 bootstrap simulations；原始 JSON bytes 因恢复进程元数据变化而不同是预期行为。
- CI：Run 49080713732 三个 jobs 全部 success，Linux checkpoint 110/110；Run 49080713737 Linux/macOS POSIX 与 Windows 2022/latest 四个 jobs 全部 success。
- 报告：`01_基础知识与术语/01.01_补充研究_56.298_checkpoint恢复完成与结果文件发布之间的跨进程故障窗口.md`；数据：`01_基础知识与术语/resources/datasets/servo-checkpoint-post-output-fsync-retry-56-298.csv`。


## 56.299 CLI checkpoint 与结果文件跨阶段故障状态矩阵
- 汇总 S0–S7：完成 checkpoint 后 SIGKILL；结果 temp fsync / replace 前失败保留旧文件；replace 后目录 fsync EIO 新文件可见但持久性未确认；fsync 成功后 close 错误；父目录移动造成 displaced-directory 提交；最后 stat 后竞争写入 last-writer-wins。
- 消费者规则：CLI 非零时不能按返回码或 basename 存在性推断结果状态；检查输出路径与 checkpoint，必要时基于已验证 COMPLETED checkpoint 重试。
- checkpoint 与结果 JSON 是两个独立原子发布对象，不构成跨文件事务；需要保留历史输出时采用每次运行唯一目标路径。
- 报告：`01_基础知识与术语/01.01_补充研究_56.299_CLIcheckpoint与结果文件跨阶段故障状态矩阵及消费者验收规则.md`；数据：`01_基础知识与术语/resources/datasets/servo-cli-checkpoint-output-publication-state-matrix-56-299.csv`。


## 56.300 CLI 共享输出路径双进程竞争与 last-writer-wins 验证
- 新增两个独立 CLI 子进程的确定性交错测试：两个不同运行定义、不同 checkpoint / lock，在同一目标 basename 不存在时均通过最终 target stat；先后 replace 均成功，第二个结果完整覆盖第一个。
- 测试逐字节比较 staged JSON 与发布后的 basename，确认文件内容原子完整；两个 checkpoint 均为 COMPLETED，但 writer-a 的输出已被 writer-b 覆盖。
- 消费者结论：checkpoint lock 不提供输出路径互斥；需要保留每次运行结果时，必须采用每次运行独立输出路径或 run 目录。
- 新增 56.300 研究报告、TaskplanRecord、CSV 数据/模板、方法说明与 Mermaid 时序图。CI Run 49084711364 四个 jobs 全部 success；Linux/macOS checkpoint suite 各 111 tests 全通过，Windows 2022/latest HANDLE 专项均 success。生产 CLI、checkpoint schema v2、lock metadata v1 和 durability policy 未变更。


## 56.301 CLI 独立运行目录唯一化与结果归档规范
- 新增标准库分配器，为每次独立执行创建 UTC 时间 + case slug + 随机后缀目录，并以 exclusive mkdir 作为最终名称冲突检查。
- 固定隔离 input/case.json、checkpoint/bootstrap-checkpoint.json、output/result.json、logs 和 metadata；输入快照保存原始字节，run.json 记录 input SHA-256 与版本化相对路径布局。
- 明确 run_directory_id 与 bootstrap replicate run_id 不同；同一次执行的恢复必须复用原目录、输入快照、checkpoint 和输出路径。重新分配目录代表新执行实例。
- 新增 manifest v1 schema、8 项分配器单测、CLI 集成 smoke 和 shell syntax CI 步骤；首次执行示例使用 `umask 077` 限制日志权限。
- 未改变原 CLI 覆盖策略、checkpoint v2、lock metadata v1、durability policy 或默认 interval=5。manifest 不构成 checkpoint/output 跨文件事务；POSIX mode 与 Windows ACL 语义区分记录。


## 56.302 运行目录生命周期、保留期限与清理保护
- 新增只读生命周期盘点器，识别 ACTIVE_LOCKED、LOCK_STATE_UNCERTAIN、ALLOCATED_OR_NOT_STARTED、INTERRUPTED_OR_IDLE、COMPLETED、COMPLETION_INCONSISTENT、UNKNOWN。
- 只有 checkpoint 和 output 都报告 COMPLETED 且输出引用本运行目录 checkpoint 时才分类为 COMPLETED；完成态默认 30 天、未启动/中断态 90 天后进入人工审查，不代表自动删除。
- 锁探测使用现有 sidecar 的非阻塞 flock，不创建/删除锁文件；锁状态不确定时 fail closed。
- 不实现自动 prune。归档前停止运行、复制完整目录、逐文件 SHA-256 验证并记录审计；归档验证和源目录清理是独立步骤。
- 新增 10 项状态测试、输出 schema、策略 CSV、审计模板、方法说明、状态图及 CI 只读 smoke。


## 56.303 运行目录归档包、逐文件 SHA-256 与恢复副本演练
- 新增完成态运行目录归档工具：要求真实目录、已存在且可获取的 lock sidecar，并在归档快照期间持有非阻塞独占 flock；锁状态不确定或被占用时拒绝。
- 校验 manifest 输入 SHA-256、checkpoint/output 的 COMPLETED 状态及 output checkpoint_path 对源 checkpoint 的精确引用。
- 生成源目录之外的 TAR 归档、逐文件字节数/SHA-256 清单及归档文件 SHA-256；验证成员路径、类型、成员清单和逐文件摘要。
- 在隔离目录执行恢复副本演练，逐文件核对路径、大小和 SHA-256；因 output 内含源 checkpoint 绝对路径，恢复状态明确为 BYTE_IDENTICAL_PATH_RELOCATION_REQUIRED，不宣称可直接续跑。
- 源目录保持不变，不删除、不重命名、不自动清理；不替代 checkpoint 内部 integrity_sha256 语义验证。
- 新增归档工具、单测、清单 schema、策略 CSV、审计模板、方法报告和 Mermaid 流程图；CI 增加归档单测与完成态运行目录 smoke。


## 56.304 运行目录恢复路径重映射与证据一致性验证
- 新增独立路径重映射工具：从 56.303 的字节一致恢复副本生成新的 relocated run copy。
- 校验 run manifest、输入 JSON SHA-256、checkpoint v2 COMPLETED 状态及生产实现相同的 canonical JSON integrity_sha256。
- 仅更新新副本 output/result.json 的 checkpointing.checkpoint_path；checkpoint payload、manifest、源恢复副本和原归档保持不变。
- 生成 relocation record，记录旧/新路径、输入/检查点摘要、源/目标文件清单摘要及验证状态。
- 成功状态 PATH_REMAP_AND_EVIDENCE_VALIDATED 不代表生产 CLI 续跑通过；production_resume_validated 固定 false。
- 新增工具、6 项单元测试、schema、策略 CSV、审计模板、流程图、研究报告和 TaskplanRecord；CI 增加单测、schema 检查和真实归档恢复副本路径重映射 smoke。



## 56.305 恢复副本的生产加载器只读预检与恢复资格判定
- 新增独立只读预检，避免调用会将 checkpoint 状态改为 IN_PROGRESS 并递增 resume_count 的生产加载器入口。
- 检查 checkpoint v2 integrity、run/source/environment fingerprints、schedule prefix、random seeds、resume_count、replicate cache 与 RNG state。
- 输出 RESUME_ELIGIBLE / RESUME_INCOMPATIBLE / RESUME_UNCERTAIN；I/O 或锁状态不确定时 fail closed。
- 预检使用已有 sidecar 的只读共享非阻塞 flock，不创建/修改 sidecar；结果明确 read_only=true、restore_executed=false。
- 新增 4 项单测、输出 schema、策略 CSV、审计模板、流程图、研究报告和 CI smoke；预检与实际恢复分阶段执行，生产 CLI 仅在二次隔离副本上执行，断言 resume_count +1、最终 COMPLETED。CI Run 49096535313 三个 jobs 全部 success。


## 56.306 只读预检与生产恢复之间的 TOCTOU 竞态及锁交接验证
- 只读预检在完整判定期间持有 sidecar 共享非阻塞 flock，并记录 checkpoint canonical SHA-256、device/inode 与文件大小。
- 预检读取前后核对 checkpoint inode 身份；锁竞争或对象身份变化时 fail closed。
- 生产 CLI 恢复时重新获取排他 flock、重新读取并校验当前 checkpoint；旧的 RESUME_ELIGIBLE 快照不作为恢复授权。
- 新增 writer 排他锁竞争与预检后 checkpoint 原子替换/指纹不匹配测试，扩展 schema 和 CI smoke。
- 测试仅覆盖本机 POSIX flock 合作进程；不宣称跨主机/NFS/SMB 锁或防御同 UID/root 恶意修改。
- 本轮 CI：Run #49097528747 success（Linux、macOS、Windows 三个 jobs 全部通过）；未覆盖跨主机锁或硬件/HIL。

## 56.307 checkpoint 锁文件身份与父目录路径竞态
- 只读预检复用生产路径规范和 sidecar 身份检查；父目录通过 `O_DIRECTORY | O_NOFOLLOW` 固定 FD，锁文件相对该 FD 打开。
- flock 获取后再次核验 sidecar fd/path inode 与父目录 pathname identity；锁文件符号链接、硬链接、打开后替换及父目录 rename/recreate 均加入确定性测试。
- 预检快照增加 lock/parent device/inode；生产恢复仍独立获取排他锁并重读，不接受预检结果作为授权。
- 报告：`01.01_补充研究_56.307_checkpoint锁文件身份替换、父目录路径变化与符号链接竞态专项验证.md`；策略与审计资源位于 `resources/datasets/servo-checkpoint-lock-path-race-policy-56-307.csv`、`resources/templates/servo-checkpoint-lock-path-race-audit-template-56-307.csv`、`resources/diagrams/servo-checkpoint-lock-path-race-56-307.mmd`。
- 边界：仅本机 POSIX 合作进程；flock 为 advisory，不防恶意同 UID/root，也不代表 NFS/SMB、HIL 或物理电机验证。

## 56.308 checkpoint 锁释放、进程异常退出与锁状态恢复
- 审计生产 `_checkpoint_lock` 正常退出时的显式 LOCK_UN 与 FD close；新增子进程 `os._exit`、SIGKILL 后由内核回收 FD 并释放 flock 的验证。
- 检查生产 sidecar FD 默认 non-inheritable / FD_CLOEXEC；额外验证调用方显式 `pass_fds` 可让子进程继承同一 open file description，导致 holder 退出后锁仍保持，直至最后继承 FD 关闭。
- 锁状态以内核 flock 为准，不以 sidecar 文件存在、PID 或 metadata 时间判断；崩溃释放锁不代表 checkpoint 内容完整，恢复仍需生产 loader 完整校验。
- 报告：`01.01_补充研究_56.308_checkpoint锁释放、进程异常退出与锁状态恢复边界验证.md`；测试：`resources/tools/test_servo_checkpoint_lock_lifecycle.py`；策略、审计模板、时序图分别位于 resources/datasets、resources/templates、resources/diagrams 的 56-308 文件。
- 边界：本轮 Linux 本机 POSIX flock；不代表 NFS/SMB、系统掉电持久性、HIL 或物理电机验证。checkpoint v2、lock metadata v1 与生产锁协议未修改。


## 56.309 checkpoint 锁竞争、等待策略与恢复操作超时边界
- 生产 `_checkpoint_lock` 采用 `LOCK_EX | LOCK_NB`，竞争时立即返回 `already locked`；无隐式等待、重试、退避或等待 deadline。
- 新增独立子进程竞争、释放后重新获取、失败 FD 关闭及 fail-fast 验证，并加入 CI。
- 等待/退避/超时/取消如有需求，应由调用方显式实现；当前生产 CLI 保持立即失败，不虚构等待功能。
- 未修改 checkpoint v2、lock metadata v1、恢复协议或默认 interval；测试边界仍为本机 POSIX flock 合作进程。


## 56.310 checkpoint 恢复期间 SIGINT 中断与状态一致性验证（CI 通过）
- 新增正式 CLI 子进程测试：在初始 checkpoint 成功持久化并进入受控计算阶段后发送 SIGINT。
- 验收进程非零退出、结果文件未发布、磁盘 checkpoint 保持最近一次提交的 IN_PROGRESS 状态且 resume_count 不变；进程退出后父进程可重新获取同一 sidecar flock。
- 新增专题报告、策略验收 CSV、审计模板、时序图与 TaskplanRecord；FRACAS CI 增加专项测试步骤。
- 本轮仅验证 POSIX 信号与 flock 的控制流，不代表真实计算任意指令点可中断或掉电持久性；不修改生产信号处理、checkpoint v2、lock metadata v1、默认 interval 或恢复协议。

## 56.311 checkpoint 中断后的已提交 replicate 进度、重算边界与恢复结果一致性验证（CI 通过）
- 审计生产 CLI 默认 checkpoint interval=5 的回调持久化边界；本任务显式以 5 次为测试值，不修改默认值。
- 新增双 CLI 子进程故障注入：第 7 个 replicate 完成后强制退出，磁盘 checkpoint 应仅保留已提交的前 5 条 attempt；恢复进程从第 6 条继续，重算剩余 15 条。
- replicate attempt、observed fit 与 RNG state 通过真实增量校准器验证；最终断言 20 条记录、checkpoint COMPLETED、resume_count=1 与结果文件发布。
- 新增专题报告、验收 CSV、审计模板、时序图和 TaskplanRecord；FRACAS CI 增加专项步骤。
- CI：Run #49104947747 success（Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 全部通过）。边界：本机 POSIX 进程异常退出测试，不代表系统掉电、网络文件系统、HIL 或实机验证；未修改 checkpoint v2、锁协议、默认 interval 或生产算法。


## 56.312 checkpoint 原子替换前后异常退出与可恢复状态判定验证（CI 通过）
- 新增生产保存路径原子替换边界的双子进程故障注入：在真实 `os.replace` 前退出，验证旧 checkpoint 字节保留且临时文件可能残留；在真实 replace 后、父目录同步前退出，验证新 checkpoint 在当前系统可见且完整性有效。
- 恢复 loader 分别读取旧版本和新版本；确认遗留临时文件不被当作 checkpoint。
- 重要边界：replace 后可见不等于目录项掉电持久性已确认；`os._exit` 不是内核崩溃或断电测试。
- 新增报告、验收 CSV、审计模板、时序图、TaskplanRecord，并加入 FRACAS CI。
- CI：Run #49105518122 success（Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 全部通过）。不修改 checkpoint v2 schema、锁协议、默认 interval、durability mode 或生产保存顺序。

## 56.313 checkpoint 恢复完整性与证据链一致性验证（CI 通过）
- 新增 `resources/tools/test_servo_checkpoint_recovery_evidence_chain.py`，基于生产 checkpoint v2 API 验证恢复证据绑定：文件 SHA-256、设备号/inode/大小、格式版本、运行定义/源代码指纹、状态、resume_count、replicate 数与 payload integrity 摘要。
- 验证正常恢复状态转换、字节相同但 inode 不同的原子替换导致旧 evidence 失效、payload 篡改导致完整性拒绝，以及运行定义不兼容的独立拒绝路径。
- 报告、验收 CSV、审计模板、时序图及每日记录已归档。
- evidence manifest 仅为测试/审计侧车，未进入生产 checkpoint 或恢复决策；未修改 checkpoint v2 schema、锁协议、默认 interval、生产算法。inode 仅在有限文件系统上下文内有意义，未签名 manifest 不提供不可抵赖性；不代表掉电、NFS/SMB、HIL 或实机验证。
- CI：Run #49106666173 success（Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 全部通过）。

## 56.314 checkpoint 多次中断恢复与随机状态确定性一致性验证（CI 通过）
- 新增多进程测试：第 7 条 attempt 后第一次退出，验证磁盘仅提交 5 条；恢复后第 12 条再次退出，验证磁盘仅提交 10 条；第二次恢复后完成 20 条，resume_count=2。
- 使用同一输入运行不中断基线，对比最终 attempt_records、RNG state、observed fit 与 bootstrap 统计量数量，验证多次恢复的确定性一致性。
- 专题报告、验收 CSV、审计模板、时序图和每日任务记录已归档；FRACAS CI 新增自动测试步骤。
- 测试显式指定 interval=5，不修改生产默认值、checkpoint v2 schema、锁协议或算法；仅覆盖本机 POSIX 进程异常退出，不代表掉电、跨平台 RNG、NFS/SMB、HIL 或实机验证。
- CI 结果待确认。


## 56.315 checkpoint 跨 Python 哈希随机化种子的恢复确定性验证（CI 通过）
- 新增独立进程测试：在 `PYTHONHASHSEED=11`、`98765`、`314159` 下执行两次中断与两次恢复，检查提交前缀 5/10/20、最终 `resume_count=2`。
- 将恢复结果与两个不同哈希种子的不中断基线比较 `attempt_records`、RNG state、observed fit 与 bootstrap statistic 数量。
- 报告、验收 CSV、审计模板、时序图及 TaskplanRecord 已归档；FRACAS CI Run [#49109819828](https://github.com/rexyll/RobotServoSystem/actions/runs/49109819828) 三个 jobs 全部 success。
- 仅验证受测 Python 版本、本机 POSIX 进程故障注入与合成输入；不证明跨版本/实现/架构复现，也不代表掉电、NFS/SMB、HIL 或实机验证。未修改生产 checkpoint v2、环境指纹、锁协议、PRNG 算法或默认 interval。


## 56.316 checkpoint 数值计算环境差异与恢复兼容边界审计（CI 通过）
- 审计当前环境指纹仅含 Python implementation/version 与 random state version；源码依赖链使用 Python 标准库，未发现 NumPy、SciPy、BLAS、LAPACK 直接导入。
- 新增 mock 边界测试：模拟 machine、float_info、byteorder 元数据变化，确认当前生产恢复策略仍接受 checkpoint；该测试不模拟真实异构硬件或 libm，也不证明跨平台数值等价。
- 专题报告、审计 CSV、模板、流程图和 TaskplanRecord 已归档；FRACAS CI Run [#49110628734](https://github.com/rexyll/RobotServoSystem/actions/runs/49110628734) 的 Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 三个 jobs 全部成功。
- 不修改生产环境指纹、checkpoint v2 schema、恢复策略或默认值；若未来要求跨平台续算，应先定义逐 bit/数值容差兼容等级。


## 56.317 跨平台数值结果一致性实测（跨平台比较通过）
- 新增 `probe_servo_cross_platform_numerics.py` 与 FRACAS 三平台矩阵，使用相同合成输入/随机种子调用生产热模型和 Bootstrap profile interval，聚合比较字段集合、`float.hex()` 位级结果及容差结果。
- Linux/macOS/Windows：热模型 6/6、Bootstrap 59/59 数值字段均位级一致；最大绝对差为 0。比较容差 relative=1e-9、absolute=1e-10。
- Linux/macOS 生产 checkpoint 创建/保存/恢复均通过，resume_count=1，RNG state SHA-256 一致；Windows 当前生产 checkpoint 锁依赖 POSIX API，明确标记不支持。
- 专题报告、CSV、审计模板、流程图及 TaskplanRecord 已归档。CI Run [#49111731019](https://github.com/rexyll/RobotServoSystem/actions/runs/49111731019) 完整 workflow 全部通过：validate、三平台数值观测与聚合比较、macOS directory-fsync portability、Windows dir_fd capability probe 均 success。
- 结果仅限当前提交、托管 runner、当前 Python 3.x 和合成输入，不构成所有架构/运行时的通用保证；不代表掉电、HIL 或物理电机验证。未修改生产 checkpoint 指纹、v2 schema、锁协议或默认值。


## 56.318 跨 Python 版本与 CPU 架构数值复现边界扩展验证（CI 通过）
- FRACAS workflow 新增 15 组 CPython 3.10–3.14 与 CPU 架构矩阵：Linux x86_64/aarch64、macOS Intel/Apple Silicon、Windows AMD64/ARM64。
- 以 Linux x86_64 / CPython 3.12.16 为基准，15 组环境的热模型 6 个数值字段和 Bootstrap 59 个数值字段全部位级一致；975 个数值字段比较最大绝对差 0，容差 relative=1e-9、absolute=1e-10 全部通过。
- 11 组 POSIX 环境本地 checkpoint restore 成功，resume_count=1，RNG state SHA-256 一致；4 组 Windows 环境按当前 POSIX 锁实现标记 NOT_SUPPORTED。
- 报告、CSV、审计模板、流程图和 TaskplanRecord 已归档。FRACAS CI Run [#49112852450](https://github.com/rexyll/RobotServoSystem/actions/runs/49112852450) 全 workflow success。
- 本地 restore 不是跨 Python 版本 checkpoint 文件交接测试；结果不构成任意输入/任意硬件的通用复现保证。不修改生产 checkpoint 指纹、schema、锁协议或默认值。


## 56.319 跨 Python 版本 checkpoint 文件交接与恢复兼容边界验证（CI 通过）
- 新增真实交接探针 resources/tools/probe_servo_checkpoint_cross_python_handoff.py：CPython 3.12.16 通过生产锁、生产 loader、原子保存生成 checkpoint，并通过 GitHub Actions artifact 将同一文件交给五个 CPython 版本独立恢复。
- 生产 loader 对 CPython 3.12.16 同版本文件交接接受，恢复对象的 resume_count=1；对 3.10.22、3.11.18、3.13.18、3.14.10 均以 bootstrap checkpoint Python environment mismatch 拒绝。
- 五个消费者读取前后 checkpoint SHA-256 均为 52aad9d0c80afa8e04104af1fdb34a78e3636a03d8e00a710e1126ca3b195c63，字节未改变；拒绝路径没有发布恢复状态或改写 checkpoint。
- 专题报告、CSV、审计模板、流程图和 TaskplanRecord 已归档。FRACAS CI Run [#49114003342](https://github.com/rexyll/RobotServoSystem/actions/runs/49114003342) 全 workflow success，包含五版本真实交接和聚合断言。
- 本轮仅覆盖 Linux x86_64 上 CPython 3.10.22–3.14.10 的真实文件交接；不代表跨 Python 实现、CPU 架构、操作系统或 checkpoint schema 版本的迁移验证。未修改生产环境指纹、checkpoint v2 schema、锁协议、恢复策略或默认参数；不代表 HIL 或实机验证。


## 56.320 跨 CPU 架构与操作系统 checkpoint 文件交接验证（CI 通过）
- Linux x86_64 / CPython 3.12.10 通过生产锁、生产 loader 和原子保存生成唯一 checkpoint artifact；同一文件被四种消费者实际下载并调用生产 loader。
- 消费平台：Linux x86_64、Linux aarch64、macOS Intel x86_64、macOS Apple Silicon arm64；均为 CPython 3.12.10，loader 均 ACCEPTED，内存恢复状态 resume_count=1。
- 四个消费者对同一 checkpoint 的 SHA-256 均为 1734413f2986802689dfd9e724a661e469d3fb07025c1e948b1a607c9b6e4372；各自读取前后字节不变。
- 专题报告、CSV、审计模板、流程图和 TaskplanRecord 已归档。FRACAS CI [Run #49115638095](https://github.com/rexyll/RobotServoSystem/actions/runs/49115638095) 全部 36 个 jobs success，跨平台 artifact 聚合断言通过。
- 结论仅说明当前 loader 在这些相同 Python 环境指纹下接受 checkpoint；不证明跨架构/OS 的完整续算、随机状态未来序列或数值结果等价。Windows 不在本轮文件交接范围内，因为当前生产锁依赖 POSIX flock。未修改生产 environment fingerprint、checkpoint schema、锁协议、恢复策略或默认参数；无 HIL/实机验证。

## 56.321 checkpoint 跨架构恢复后的随机数状态延续与增量计算一致性验证
- Linux x86_64 / CPython 3.12.10 通过生产 CLI 生成提交5条 replicate 的真实 checkpoint；第7条完成时注入进程退出。相同 artifact 交给 Linux x86_64、Linux aarch64、macOS Intel x86_64、macOS Apple Silicon arm64 四个平台。
- 四个平台均由生产 loader 恢复并继续完成20条 replicate，`resume_count=1`；各平台 RNG state、attempt records、observed fit 和 Bootstrap 统计量数量与本平台不中断基线精确一致，跨平台聚合也精确一致。
- 交接前 checkpoint SHA-256：`fc9c0f27a1ba33f2b2a70b4ae53d5777b17bcdfd88949b8050d288eb76db6753`。恢复时生产 CLI 正常更新 checkpoint 为 COMPLETED，故恢复前后摘要变化是预期状态提交。
- 专题报告、CSV、审计模板、流程图和 TaskplanRecord 已归档。FRACAS CI [Run #49117654272](https://github.com/rexyll/RobotServoSystem/actions/runs/49117654272)：四个平台续算及聚合比较成功。
- 结果仅覆盖当前合成输入、CPython 3.12.10 和托管 runner，不外推任意 Python/CPU/libm/输入；Windows文件交接、掉电/NFS/SMB/HIL/实物机器人不在范围内。未修改生产 checkpoint schema、环境指纹、锁协议、恢复策略、PRNG 算法、默认 interval 或生产算法。

## 56.322 checkpoint 跨架构恢复后再次中断与二次恢复闭环验证
- 同一 Linux x86_64 / CPython 3.12.10 生产 checkpoint 交接给 Linux x86_64、Linux aarch64、macOS Intel x86_64、macOS Apple Silicon arm64 四个平台。各平台首次恢复后推进到第12条并注入进程退出；磁盘只提交10条，`IN_PROGRESS`、`resume_count=1`，没有发布结果。
- 第二次恢复从10条前缀继续至20条，最终 `COMPLETED`、`resume_count=2)，才发布结果。四个平台 RNG state、attempt records、observed fit、Bootstrap统计量数量与不中断基线及彼此精确一致。
- 生产 checkpoint SHA-256：`fc9c0f27a1ba33f2b2a70b4ae53d5777b17bcdfd88949b8050d288eb76db6753`。专题报告、CSV、审计模板、流程图和 TaskplanRecord 已归档。
- FRACAS CI [Run #49118809622](https://github.com/rexyll/RobotServoSystem/actions/runs/49118809622)：42/42 jobs success。
- 仅覆盖当前合成输入、CPython 3.12.10、四种托管 runner 和进程退出注入；不代表掉电/内核崩溃、任意运行时/平台、Windows文件交接、NFS/SMB/HIL或实物机器人。生产 checkpoint schema、指纹、锁协议、恢复策略、PRNG算法、默认interval和生产算法未修改。

## 56.323 checkpoint 恢复数据损坏检测与拒绝边界验证
- 新增 `test_servo_checkpoint_corruption_rejection.py`，覆盖字节摘要不匹配、attempt_records 结构不完整（重算外层摘要）、无效 PRNG state（重算外层摘要）三种损坏。生产 loader 全部 fail-closed。
- 拒绝后 checkpoint 字节、SHA-256、device/inode 均保持不变；不发布结果、不静默创建空 checkpoint、不自动回退。FRACAS [Run #49120047150](https://github.com/rexyll/RobotServoSystem/actions/runs/49120047150)：42/42 jobs success。
- 完整性摘要不是密钥签名，不能排除结构合法但恶意伪造的内容。当前无自动回退策略；唯一 checkpoint 不可信时应拒绝并人工调查/从可信备份恢复。生产 schema、摘要算法、锁、恢复策略、PRNG、默认 interval 未修改。

## 56.324 checkpoint 可信备份与人工恢复演练
- 新增 `test_servo_checkpoint_trusted_backup_rehearsal.py`：真实增量计算生成 checkpoint，主文件和损坏备份副本均由生产 loader 拒绝；经独立 SHA-256/运行定义/源码/环境证据校验的备份由人工恢复后，生产 CLI 续算并与不中断基线比较。
- 本任务验证人工恢复流程，不增加自动回退；测试侧证据清单不是数字签名，需独立保护。生产 schema、摘要算法、锁、恢复策略和默认 interval 未修改。

## 56.325 checkpoint 备份传输中断、重复传输与接收端完整性验证
- 新增 `test_servo_checkpoint_backup_transfer.py`：模拟分块传输中断、完整重传、重复投递和损坏数据拒绝；接收端校验 SHA-256/manifest 后才原子提升文件，并使用生产 loader/CLI 续算与基线比较。
- 这是本地文件传输故障模拟，不代表真实网络/TLS/异机传输服务。Manifest 非数字签名；生产 checkpoint schema、锁和默认 interval 未修改。

## 56.326 checkpoint 接收端并发发布与重复任务幂等验证
- 新增 `test_servo_checkpoint_backup_concurrent_publish.py`，验证多个并发任务竞争同一目标时，独立 staging、摘要校验、POSIX 发布锁、原子发布、重复任务幂等跳过和损坏副本拒绝。
- 测试使用合成 checkpoint 字节隔离并发发布策略，不代表生产接收端协议或跨主机/NFS/SMB/对象存储一致性已验证。

## 56.327 checkpoint 接收端发布崩溃、锁释放与 staging 清理恢复验证
- 新增 publisher crash recovery 测试：覆盖原子替换前/后进程异常退出、flock 随进程退出释放、活跃 staging 清理拒绝、陈旧 staging 清理及重试幂等。
- 目标文件在故障点始终为完整旧版本或完整新版本；清理演练仅在取得独占发布锁后删除显式 staging 候选，并保留已发布目标。
- 测试侧清理策略不代表生产自动清理器；验证范围为 POSIX 本地文件系统进程退出，不代表掉电/内核崩溃或网络文件系统。生产 checkpoint schema、锁协议、完整性算法、恢复策略和默认 interval 未修改。

## 56.328 checkpoint 接收端发布符号链接与硬链接边界验证
- 新增发布路径链接边界测试：拒绝 staging 符号链接和硬链接；验证 destination 为符号链接时原子替换目录项而不修改外部 referent；验证普通单链接 staging 发布。
- 该验证使用独立测试侧发布器，不代表生产接收服务已具备相同防护；lstat 与 replace 之间仍存在 TOCTOU 窗口。仅覆盖 POSIX 本地文件系统，未修改生产 checkpoint 协议或默认 interval。

## 56.329 checkpoint 接收端发布父目录替换竞态与 dirfd 锚定验证
- 新增确定性竞态测试：staging 校验后替换接收父目录，复现路径字符串发布被重定向到新目录；对照验证使用目录 fd 和 src_dir_fd/dst_dir_fd 后仍发布到最初打开的目录对象。
- 新增专题报告、CSV、审计模板、流程图和每日记录，并接入 FRACAS CI。
- 结论是路径字符串操作存在父目录替换窗口；dirfd 锚定可在本测试模型中固定目录对象。测试侧模型不代表生产服务已有该防护；仅覆盖支持 dir_fd 相对 replace 的 POSIX runner，不代表 NFS/SMB、掉电或实机验证。未修改生产 checkpoint schema、锁协议、完整性算法、恢复策略或默认 interval。

## 56.330 checkpoint 接收端 dirfd 下 staging 目录项替换竞态验证
- 补充确认目录 fd 只固定父目录对象，不固定 staging basename 对应的 inode：在 staging fd 校验后替换 basename，仅按 dir_fd 相对 replace 仍会发布替代 inode。
- 增加已打开 fd 与目录项 st_dev/st_ino 身份复核，检测复核前的替换并拒绝发布；明确复核后至 rename 前仍有 TOCTOU 窗口。
- 专题报告、CSV、审计模板、流程图和每日记录已归档并接入 FRACAS CI。仅为独立测试侧模型，不代表生产防护；未修改生产 checkpoint schema、锁协议、完整性算法、恢复策略或默认 interval。


## 56.331 checkpoint 接收端发布文件权限、umask 与目录访问边界验证
- 新增 test_servo_checkpoint_publisher_permission_boundaries.py：验证 umask 0077/0027/0002 形成的 staging mode，以及 os.replace 后目标承接 staging inode 权限而非旧目标权限。
- 验证父目录缺少 write 或 execute 权限时拒绝替换；只有 write+execute、没有 read 时，对已知 basename 仍可替换。
- 报告、CSV、审计模板、流程图和每日任务记录已归档并接入 FRACAS CI。测试仅是 POSIX 本地权限模型，不覆盖 ACL、xattr、跨 UID、MAC、网络文件系统或掉电；未修改生产 checkpoint schema、锁、完整性算法、恢复策略与默认 interval。


## 56.333 多线程服务中的进程级 umask 竞态与私有文件创建策略验证
- 新增 test_servo_checkpoint_publisher_umask_concurrency.py：确定性复现一个线程临时放宽 umask 会改变其他线程创建文件的 mode；创建时显式请求 0600 的私有 staging 文件不会被 umask 放宽。
- 验证事后 fchmod 可修正 mode，但不能消除创建到修正之间的初始暴露窗口；测试线程退出后恢复原始 umask。
- 报告、CSV、审计模板、流程图和每日记录已归档并接入 FRACAS CI。仅为 POSIX 测试侧模型，不代表生产实现已统一加固；未修改生产 checkpoint schema、锁、完整性算法、恢复策略或默认 interval。


## 56.334 checkpoint 接收端 staging 所有权、setgid 目录与发布后访问控制边界验证
- 新增 test_servo_checkpoint_publisher_ownership_boundaries.py：验证 os.replace 后目标继承 staging inode UID/GID/mode；setgid 目标目录不会自动改写移入 staging 的 GID。
- 增加需要 root 的跨 UID 场景：nobody 所有的 0600 staging 替换 daemon 所有旧目标后，目标转为 staging owner，daemon 身份无法继续读取。
- FRACAS 分别以普通 runner 和 sudo root 运行测试，覆盖非特权与跨身份边界。独立 POSIX 测试模型，不代表生产服务已有 UID/GID 政策；未修改生产 checkpoint schema、锁、完整性算法、恢复策略或默认 interval。


## 56.335 checkpoint 接收端 POSIX ACL、default ACL 与原子发布继承边界验证
- 新增 test_servo_checkpoint_publisher_acl_boundaries.py：验证外部 staging rename 不会合并 receiver default ACL；receiver 内创建 staging 会继承 default ACL 并随 inode 保留。
- 验证请求 mode 0600 时继承命名 ACL 项被 mask 限制；chmod 0640 会将 ACL mask 扩大为 r--，可能激活命名用户读取权限。
- FRACAS job 显式安装 acl 包；不支持 POSIX ACL 的环境不作为成功 skip。独立 Linux/POSIX 测试侧模型，不代表生产服务已有 ACL 策略；未修改生产 checkpoint schema、锁、完整性算法、恢复策略或默认 interval。


## 56.336 checkpoint 接收端 sticky bit 目录与原子发布所有权限制验证
- 新增 `test_servo_checkpoint_publisher_sticky_directory.py`：在 Linux sticky bit 目录中，以真实 nobody 身份复现“拥有 staging 但不拥有旧目标或接收目录”时替换被拒绝（`EPERM`）；源与目标内容、device/inode、UID 保持不变。
- 验证目标文件所有者例外，以及接收目录所有者例外；成功替换后目标承接 staging inode。
- 专题报告、CSV、审计模板、流程图和每日记录已归档并接入 FRACAS CI。该测试显式降权，避免 root 的 `CAP_FOWNER` 绕过 sticky bit。
- 独立 Linux 本地文件系统测试模型，不证明生产接收服务已有 sticky-bit 防护；不覆盖 NFS/SMB、容器 user namespace、idmapped mounts、MAC、Windows ACL、掉电或真实网络传输。未修改生产 checkpoint schema、锁协议、完整性算法、owner/group 策略、恢复策略或默认 interval。


## 56.337 checkpoint 接收端 sticky bit 源/目标目录项独立权限校验
- 新增 `test_servo_checkpoint_publisher_sticky_entry_rules.py`，补充验证 sticky 目录下源 staging 与已有目标目录项分别受所有者约束：发布者仅拥有目标、但 staging 属于第三方时仍返回 `EPERM`，源和目标均不变。
- 验证目标名不存在时，非源文件所有者仍无法移除 staging；源由发布者所有时可发布到新目标名，目标承接 staging inode。
- 与 56.336 合并形成源所有者、目标所有者、目录所有者三类权限矩阵；专题报告、CSV、审计模板、流程图和每日记录已归档并接入 FRACAS CI。
- 独立 Linux 本地文件系统测试模型，不代表生产服务已实现 sticky bit 预检；不外推至 NFS/SMB、容器 user namespace、idmapped mounts、MAC 或 Windows ACL。未修改生产 checkpoint schema、文件格式、锁、完整性算法、owner/group 策略、恢复策略或默认 interval。


## 56.338 checkpoint 接收端跨目录 rename 的源/目标 sticky bit 独立约束
- 新增 `test_servo_checkpoint_publisher_sticky_cross_directory.py`，分别验证 sticky source directory 与 sticky destination directory 的所有权约束；源目录不允许移走第三方 staging 时返回 `EPERM)，目标目录不允许替换第三方旧目标时同样返回 `EPERM)。
- 验证 sticky destination 下目标名不存在时允许创建新目录项；验证源目录所有者例外，即使 staging 文件属于其他 UID 也可以移动。
- 四项测试在本地 Linux root 环境 4/4 通过；测试实际降权为 nobody，文件所有者使用 daemon，排除 root `CAP_FOWNER`。
- 专题报告、CSV、审计模板、流程图和每日记录已归档，FRACAS 增加独立 root 专项 job。结果仅代表同一 Linux 本地文件系统，不代表生产 publisher 防护，也不覆盖跨设备 `EXDEV)、NFS/SMB、容器 user namespace、MAC 或 Windows ACL。
- 未修改生产 checkpoint schema、文件格式、锁协议、完整性算法、owner/group 策略、恢复策略、默认 interval 或生产计算算法。
- 前序 56.337 FRACAS [Run #49232281131](https://github.com/rexyll/RobotServoSystem/actions/runs/49232281131) 在重跑取消的 macOS arm64 job 后，53/53 jobs success；Safety audit [Run #49232281136](https://github.com/rexyll/RobotServoSystem/actions/runs/49232281136) 2/2 success。


## 56.339 checkpoint 接收端目录 write/execute 权限与 sticky bit 组合边界
- 新增 test_servo_checkpoint_publisher_directory_access.py，验证跨目录 rename 对源目录和目标目录分别要求 write+execute/search：任一目录缺少 write 或 execute 均拒绝并返回 EACCES，源与目标文件对象不变。
- 验证两目录都无 read 位、但有 write+execute 和满足 sticky 所有权条件时，对已知 basename 仍可成功 rename；目标承接 staging inode。
- 新增专题报告、CSV、审计模板、流程图和每日记录并接入 FRACAS；本地 Linux root 环境测试 5/5 通过，子进程降权为 nobody。
- 独立 Linux 本地文件系统语义测试，不代表生产 publisher 已实施权限预检；不覆盖 NFS/SMB、ACL/MAC 叠加、容器 user namespace、idmapped mounts、跨设备 EXDEV 或 Windows ACL。未修改生产 checkpoint schema、锁、完整性算法、owner/group 策略、恢复策略或默认 interval。
- 前序 56.338 跨目录 sticky 专项 [Run #49239283940](https://github.com/rexyll/RobotServoSystem/actions/runs/49239283940) 的专项 job 4/4 成功；Safety audit [Run #49239284027](https://github.com/rexyll/RobotServoSystem/actions/runs/49239284027) 成功。


## 56.340 checkpoint 接收端 POSIX ACL、ACL mask 与 sticky bit 叠加边界
- 新增 test_servo_checkpoint_publisher_acl_sticky.py：以 system.posix_acl_access xattr 对 source/receiver 目录授予 named-user ACL，并控制 ACL mask。
- 验证 ACL mask 将 named ACL rwx 限制为 rw- 时，源或目标目录缺少 execute 均返回 EACCES；ACL 完整授予 rwx 仍不能绕过 sticky source 的第三方 staging 限制或 sticky receiver 的第三方旧目标限制（均 EPERM）。
- 验证 ACL write/execute 与 sticky owner 条件同时满足时替换成功，目标承接 staging inode。新增专项测试本地 Linux root 环境 5/5 通过。
- 专题报告、CSV、审计模板、流程图及每日记录已归档并接入 FRACAS。独立 Linux POSIX ACL/sticky 语义测试，不证明生产 publisher 已实施 ACL 检查；不覆盖 default ACL、NFS/SMB、MAC、容器 user namespace、idmapped mounts、跨设备 EXDEV 或 Windows DACL。
- 未修改生产 checkpoint schema、文件格式、锁、完整性算法、owner/group 策略、恢复策略、默认 interval 或生产计算算法。
- 前序 56.339 FRACAS [Run #49239902858](https://github.com/rexyll/RobotServoSystem/actions/runs/49239902858)：55/55 jobs success；Safety audit [Run #49239902845](https://github.com/rexyll/RobotServoSystem/actions/runs/49239902845)：success。

## 56.341 checkpoint 接收端 default ACL、umask 与 staging 创建位置联合边界
- 新增 `resources/tools/test_servo_checkpoint_publisher_default_acl_umask.py`，以不同非 root UID 创建 staging，并用独立 named ACL 用户验证实际权限。
- 接收目录有 default ACL 时，mode 0666 + umask 0777 得到 mode 0660；创建 mode 0640/0600 分别将继承 ACL mask 限制为 r--/---。
- receiver 内创建的 staging 经 rename 保留 inherited access ACL；外部无 default ACL 目录创建的 staging 不会在 rename 时合并 receiver default ACL，也不会继承被替换旧目标的 ACL。
- 新增专题报告、CSV、审计模板、流程图和每日记录并接入 FRACAS。独立 Linux POSIX ACL 测试模型，不调用生产 publisher；未修改生产 checkpoint schema、锁、完整性算法、owner/group 策略、恢复策略或默认 interval。

## 56.342 checkpoint 接收端 setgid、default ACL 与 staging GID 联合边界
- 新增 resources/tools/test_servo_checkpoint_publisher_setgid_acl.py，使用 root harness 与 nobody/daemon 两个不同非 root 身份验证 GID 继承、ACL 有效权限及 rename 后元数据。
- receiver 内创建 staging 时继承 setgid 目录 GID 和 default ACL；mode 0666 + umask 0777 得到 mode 0660，daemon 组可读写；mode 0600 虽继承接收组 GID，但 ACL mask 为 ---、reader 得到 EACCES。
- 外部 staging rename 到 setgid receiver 后保留源 inode 的 UID/GID/mode/access ACL，不会获得 receiver setgid GID 或 default ACL；staging 在其他 setgid 源目录创建时，rename 后仍保留源目录继承的 GID。
- 新增专题报告、CSV、审计模板、流程图和每日记录并接入 FRACAS。独立 Linux POSIX ACL/setgid 测试模型，不调用生产 publisher；未修改生产 checkpoint schema、锁、完整性算法、owner/group 策略、恢复策略或默认 interval。

## 56.343 checkpoint 发布前后显式 owner/group、mode 与 ACL 修订失败窗口
- 新增 resources/tools/test_servo_checkpoint_publisher_metadata_repair.py，使用 root harness 与 nobody/daemon 身份验证 fchown/chgrp、fchmod/chmod、POSIX ACL 修订和 os.replace 的先后顺序。
- rename 前 chgrp 或 ACL 修订失败返回 EPERM 时，旧目标与 staging 均保持原 inode；rename 后同样失败时，新 inode 已发布，旧目标已被替换，后置 metadata 失败不代表发布未发生。
- 验证 staging 在 rename 前完成 GID/mode/ACL 规范化后，目标首次可见即具有已核验元数据；验证 chown 改变 GID 后清除 setgid，chmod 可恢复指定 mode，并会改变 POSIX ACL mask 和 named-user 有效权限。
- 新增专题报告、CSV、审计模板、流程图和每日记录并接入 FRACAS。独立 Linux 测试模型，不调用生产 publisher；未修改生产 checkpoint schema、锁、完整性算法、owner/group 策略、恢复策略或默认 interval。

## 56.344 checkpoint 原子替换期间文件描述符快照与并发读取者可见性
- 新增 resources/tools/test_servo_checkpoint_publisher_reader_views.py，覆盖已打开旧目标 fd、预先打开 staging fd 与 replace 后新路径读取者的 inode 视图。
- 验证旧读者 fd 在 replace 后仍引用旧 inode；预先打开的 staging fd 在发布后仍引用新 target inode，通过该 fd 修改 mode 会反映到 target 路径而不改变旧 inode。
- 使用 4 个读取线程并发观察 100 次 os.replace；每次以单 fd 执行 fstat/read/fstat，验证固定长度、generation、SHA-256 与 mode 一致，未观察到半成品或混合代际数据。
- 新增专题报告、CSV、审计模板、时序图和每日记录并接入 FRACAS。独立 Linux 本地文件系统模型，不调用生产 publisher 或生产 reader；未修改生产 checkpoint schema、锁、完整性算法、恢复策略或默认 interval。

## 56.345 checkpoint 并发替换期间独立 stat/open 的跨 inode 观察风险
- 新增 resources/tools/test_servo_checkpoint_publisher_path_stat_open_race.py，利用线程事件确定性复现 stat(path) 与 open(path) 两次独立路径解析跨越 os.replace 的竞态。
- 验证先 stat 后 open 可组合出旧 inode 元数据与新 inode 内容；先 open 后 stat 可组合出旧 fd 内容与新路径元数据。
- 用单次 open 后同一 fd 执行 fstat/read/fstat 作对照，证明 fd 快照持续引用一个 inode；路径随后切换到新 inode不改变该 fd。
- 新增专题报告、CSV、审计模板、时序图和每日记录并接入 FRACAS。独立 Linux 本地文件系统模型，不调用生产 reader/publisher；未修改生产 checkpoint schema、锁、完整性算法、恢复策略或默认 interval。

## 56.346 checkpoint 替换后旧 inode 的 fd 生命周期、备份清理与空间回收边界
- 新增 resources/tools/test_servo_checkpoint_publisher_unlinked_inode_lifetime.py，验证 replace 删除旧路径后打开 fd 仍能读取旧 inode，nlink 可降至 0，Linux procfs fd 显示 deleted，st_blocks 仍可通过 fd 读取。
- 验证 hard-link backup 从 nlink 2→1→0 的清理过程；backup unlink 后 fd 继续读取旧数据，最后 fd close 后 procfs descriptor 条目消失。
- 验证多个延迟读取者持有旧 inode 时，关闭一个 fd 不影响其他 fd；最后一个 fd 关闭前旧 inode 仍可访问。
- 新增专题报告、CSV、审计模板、时序图和每日记录并接入 FRACAS。未将 statvfs 可用空间变化作为可移植断言；实际块回收时机取决于文件系统和其他内核引用。
- 独立 Linux 本地文件系统测试模型，不调用生产 publisher/reader；未修改生产 checkpoint schema、锁、完整性算法、恢复策略或默认 interval。

## 56.347 checkpoint mmap 映射跨 unlink 与 fd 关闭的 inode 生命周期
- 新增 `test_servo_checkpoint_publisher_mmap_lifetime.py`：验证原子替换后旧 inode 的 nlink 归零；关闭原始 fd 后，`/proc/self/fd` 项消失，但已建立 mmap 映射仍能读取旧数据。
- 验证两个独立映射分阶段关闭：关闭一个 mapping 不影响另一个，最后一个 mapping 关闭后该映射对象不可再访问；新路径与旧映射分别看到新/旧代际。
- 新增专题报告、CSV、审计模板、生命周期图和每日记录并接入 FRACAS CI。
- 仅为 Linux 本地文件系统测试侧模型；不测定物理块即时回收，不覆盖共享可写映射、COW、截断、网络文件系统、Windows、掉电或生产 reader。未修改生产 checkpoint schema、锁、完整性算法、恢复策略或默认 interval。

## 56.348 checkpoint 原位截断对既有 mmap 映射的 SIGBUS 边界
- 新增 `test_servo_checkpoint_publisher_mmap_truncate_sigbus.py`：验证 Linux 普通文件 mmap 在原位截断后，最后一个部分页 EOF 后区域的零填充读取，以及完全位于新 EOF 后的整页访问触发 SIGBUS。
- SIGBUS 只在隔离子进程触发，父进程检查退出信号；另以 os.replace 对照证明路径替换不等于原位截断，旧 mapping 仍引用旧 inode。
- 新增专题报告、CSV、审计模板、边界图和每日记录并接入 FRACAS CI。仅 Linux 测试侧模型，不代表生产 reader 使用 mmap 或具备防截断保护；未修改生产 checkpoint schema、锁、完整性算法、恢复策略或默认 interval。


## 56.349 checkpoint mmap 与并发原位截断竞态窗口压力验证
- 新增 `test_servo_checkpoint_publisher_mmap_truncate_race.py`：在三个隔离子进程中并发执行 mmap 页读取与反复 `ftruncate(0)` / 恢复长度；父进程分类 SIGBUS 或带完整计数的正常结束。
- 测试允许竞态因调度而未命中 SIGBUS；正常结束不构成并发安全证明。所有潜在 SIGBUS 均限制在子进程内。
- 增加 128 次并发 `os.replace` 对照，验证旧 mapping 保持旧 inode 内容；新增专题报告、CSV、审计模板、竞态图和每日记录并接入 FRACAS CI。
- 独立 Linux 测试侧模型，不代表生产 reader 使用 mmap 或已有防截断保护；未修改生产 checkpoint schema、文件格式、环境指纹、锁协议、完整性算法、恢复策略、权限策略或默认 interval。

- CI 专项 job 于 2026-12-14 在 Ubuntu 26.04.1 / CPython 3.15.2 成功（2/2）；3 个并发子进程均观察到 SIGBUS，原子替换对照通过。Safety audit 2/2 成功；FRACAS 全矩阵当时仍在运行。

 
## 56.350 Linux advisory flock 对 checkpoint mmap 生命周期与截断协调边界
- 新增 test_servo_checkpoint_publisher_mmap_flock_lifecycle.py：reader 持 LOCK_SH + mmap 时，遵守协议的 publisher 无法取得 LOCK_EX；reader 关闭映射并释放共享锁后，publisher 才能截断。
- 增加绕过锁协议的隔离子进程用例：publisher 不调用 flock 仍可 ftruncate，reader 对超出 EOF 的映射页访问由子进程 SIGBUS 终止。
- 验证 os.replace 后 flock 仍附着旧 inode；新路径 inode 可独立取得 LOCK_EX，说明 pathname 替换不会把旧 inode 锁迁移到新 inode。
- 新增报告、CSV、审计模板、锁生命周期图和每日记录并接入 FRACAS CI。独立 Linux 测试模型，不证明生产实现采用 flock；未修改现有生产锁协议及 checkpoint 行为。

- 56.350 专项 CI 于 2026-12-14 成功（3/3）：合作式 LOCK_SH/LOCK_EX 协调、绕过 advisory lock 后 SIGBUS、os.replace 后 inode 锁域区分；Safety audit 2/2。FRACAS 总矩阵当时仍为 46/62 success、11 in progress、5 queued。

- 56.351 新增 Linux flock fd 生命周期研究：区分 dup 最后引用关闭、同 PID 独立 open、fork 继承、exec 的 FD_CLOEXEC 与 os._exit 释放；新增独立测试 5 项、专题报告、审计模板、CSV、流程图并接入 FRACAS。仅为 Linux 测试模型，不修改生产锁协议。

- 56.351 CI 实际验证：Linux 专项 job 在 Ubuntu 26.04.1 / CPython 3.15.2 运行 5 项测试，5/5 通过；安全审计 2/2 成功。FRACAS 总矩阵仍在运行（最近检查 58 jobs：25 success、14 in progress、19 queued）。

- 56.352 新增 Linux flock 多 reader / publisher 竞争验证：3 个共享 reader 并存、publisher 等待最后一个 reader、阻塞 writer 被终止后的队列恢复；另记录 5 轮 late reader 与已排队 writer 的实际获取顺序，不假定 FIFO/公平性。已归档测试、报告、数据、模板、时序图和 Linux man-page 参考资料。

- 56.353 新增 Linux flock reader 到达压力与 writer-intent gate 实验：writer 已排队后 8 个 late readers 的实际获取、双锁门闩阻止新 reader admission、writer SIGKILL 后锁释放。公平性只记录本地观察；门闩仅在 writer 已拿到 gate 后生效，不保证 gate 获取公平，也不修改生产锁协议。

- 56.354 新增 Linux flock sidecar 生命周期实验：unlink+重建、os.replace、同文件系统目录 rename、copy+unlink 迁移，比较旧 holder 与新路径的 inode/锁域。新增测试、专题报告、CSV、模板、时序图和 flock(2) 参考资料；仅独立 Linux 模型，不改生产锁协议。

- 56.354 专项 CI 在 Ubuntu 26.04.1 / CPython 3.15.2 通过 4/4：sidecar unlink/recreate、os.replace、同文件系统目录 rename、copy+unlink 迁移；Safety audit 2/2。FRACAS 最近检查 65 jobs：18 success、16 in progress、31 queued，尚未完成。

- 56.355 新增 Linux dir_fd/openat sidecar 路径锚定验证：目录 rename 与旧路径 symlink redirect 后，固定 directory fd + 相对 basename 仍定位原目录；绝对路径忽略 dir_fd；同目录内 sidecar unlink/recreate 仍形成新 inode 锁域。已归档测试、专题报告、CSV、模板、时序图和参考资料，未改生产锁协议。


## 56.355 Linux dir_fd / openat 锚定 sidecar 目录解析边界
- Linux 专项 job [151744766297](https://github.com/rexyll/RobotServoSystem/actions/runs/49315629588/job/151744766297) 在 Ubuntu 26.04.1 / CPython 3.15.2 成功：3/3 测试通过，覆盖目录 rename 后 dir_fd 仍锚定原目录、旧路径 symlink 重定向、absolute path 忽略 dir_fd，以及同目录 sidecar unlink/recreate 后产生新 inode。
- Safety Audit [Run #49315629628](https://github.com/rexyll/RobotServoSystem/actions/runs/49315629628) 2/2 jobs success。
- FRACAS 总矩阵 [Run #49315629588](https://github.com/rexyll/RobotServoSystem/actions/runs/49315629588) 最终 conclusion=failure，但 job 级结果为 64 success、4 cancelled、3 skipped、0 failure；属于矩阵未完整执行，不能写作全矩阵通过，也未观察到测试 job 失败。
- 独立 Linux 测试模型，不表示生产 checkpoint publisher 已改用 dir_fd；未修改生产锁协议、checkpoint schema 或恢复策略。


## 56.356 Linux AF_UNIX SCM_RIGHTS 文件描述符传递与 flock 共享语义
- 新增 Linux 专项实验：区分传递 directory fd 后由接收端相对打开 sidecar（新 open file description、独立 flock 竞争），与直接传递已加锁 sidecar fd（共享 open file description，接收端可执行 LOCK_UN 解除发送端锁）。
- 验证 recvmsg(MSG_CMSG_CLOEXEC) 为接收 fd 设置 FD_CLOEXEC；专项测试与 CI 已接入，结果以该轮 job log 为准。
- 仅为独立 Linux 测试模型，不修改生产 checkpoint 锁协议或恢复实现。

- 56.356 专项 CI [Run #49321828999 / job 151766955381](https://github.com/rexyll/RobotServoSystem/actions/runs/49321828999/job/151766955381)：Ubuntu 26.04.1 / CPython 3.15.2，2/2 测试成功。directory fd SCM_RIGHTS 传递保留路径锚点，接收端相对打开 sidecar 形成独立 flock 参与者；直接传递已加锁 sidecar fd 则共享 open file description，接收端可解除发送端锁。Safety Audit 2/2；FRACAS 总矩阵记录时仍在运行。


## 56.357 Linux AF_UNIX peer credentials 身份时点
- 新增测试区分 `SO_PEERCRED` 的 connect/socketpair 时凭据快照与 `SO_PASSCRED` 产生的逐消息 `SCM_CREDENTIALS`，并与同一个消息携带的 `SCM_RIGHTS` descriptor 关联验证。
- 增加 pathname listener / child connect 对照，明确只有新连接建立时 `SO_PEERCRED` 才对应该 connector；独立测试、报告、参考资料和 CI job 已归档，结果以 job log 为准。

- 56.357 专项 CI [Run #49322586940 / job 151769667545](https://github.com/rexyll/RobotServoSystem/actions/runs/49322586940/job/151769667545)：Ubuntu 26.04.1 / CPython 3.15.2，2/2 测试成功；验证 SO_PEERCRED 的建立时快照、SCM_CREDENTIALS 的逐消息发送方身份及同消息 SCM_RIGHTS 接收。Safety Audit 2/2；FRACAS 总矩阵记录时仍运行。


## 56.358 Linux openat2 RESOLVE_* 路径解析约束
- 新增 Linux x86_64 openat2 专项实验，验证 RESOLVE_BENEATH 拒绝 .. / 绝对路径 / 逃逸 symlink，RESOLVE_IN_ROOT 重解释绝对路径并钳制 ..，RESOLVE_NO_SYMLINKS 与 O_NOFOLLOW 范围差异，以及 RESOLVE_NO_MAGICLINKS 和 RESOLVE_NO_XDEV 的错误语义。
- 同步新增 syscall 测试、专题报告、参考摘要、CSV、审计模板、流程图和 FRACAS job；不表示生产 checkpoint publisher 已采用 openat2。

- 56.358 专项 CI [Run #49324006638 / job 151774742926](https://github.com/rexyll/RobotServoSystem/actions/runs/49324006638/job/151774742926)：Ubuntu 26.04.1 / CPython 3.15.2，5/5 测试成功，验证 BENEATH、IN_ROOT、NO_SYMLINKS、NO_MAGICLINKS 和 NO_XDEV 路径约束。Safety Audit 2/2；FRACAS 矩阵记录时仍在运行。


## 56.359 Linux openat2 BENEATH 与 symlink TOCTOU 竞态
- 新增确定性对照：realpath 预检确认路径在 trusted 树内后，原子替换 symlink 到 sibling outside；普通 dirfd-relative open 仍读到树外 payload，而 openat2(BENEATH|NO_MAGICLINKS) 对同一路径返回 EXDEV。
- 新增并发 symlink target 原子替换压力测试，要求 openat2 的每次成功结果只能来自树内数据，允许 EXDEV/EAGAIN/ENOENT 安全失败；不要求一定观察到 EAGAIN，也不把一次压力运行当形式化证明。
- 新增测试、专题报告、参考摘要、CSV、审计模板、时序图和 FRACAS job；不修改生产路径处理。

- 56.359 专项 CI [Run #49324781379 / job 151777532790](https://github.com/rexyll/RobotServoSystem/actions/runs/49324781379/job/151777532790)：Ubuntu 26.04.1 / CPython 3.15.2，2/2 测试成功；realpath+open 的 TOCTOU 对照与 BENEATH 并发 symlink stress 均通过。FRACAS 矩阵仍执行中。


## 56.360 Linux openat2 O_PATH|O_NOFOLLOW symlink inode 句柄
- 新增专项测试：在 RESOLVE_NO_SYMLINKS 下，最终 symlink 组件配合 O_PATH|O_NOFOLLOW 可返回 symlink inode fd；通过 fstat 和 readlinkat(fd, "") 检查对象；路径被替换后旧 fd 仍引用旧 symlink。中间 symlink 仍被 ELOOP 拒绝。
- 增加 procfs 最终 magic-link 的 O_PATH inspect handle 对照、研究报告和 FRACAS job；不修改生产 symlink 策略。

- 56.360 专项 CI [Run #49325580590 / job 151780383224](https://github.com/rexyll/RobotServoSystem/actions/runs/49325580590/job/151780383224)：Ubuntu 26.04.1 / CPython 3.15.2，3/3 测试成功；验证 O_PATH|O_NOFOLLOW 获取最终 symlink/magic-link inode 句柄、空路径 readlinkat 与路径替换后 inode 稳定性。Safety Audit 2/2；FRACAS 矩阵记录时仍执行中。


## 56.361 Linux openat2 路径约束与 hard link inode 来源边界
- 新增实验：同一文件系统外部 regular file 的 hard link 别名放在 dirfd 根目录内；openat2(BENEATH|NO_XDEV|NO_MAGICLINKS) 允许打开该名字，fstat 显示与根外别名相同 dev/inode 且 nlink=2。
- symlink 逃逸仍被 EXDEV 拒绝；对两个 hardlink 名称独立 open 后的 flock 争用确认在测试本地文件系统上共享同一锁域。该实验说明路径 containment 不等于 inode provenance/唯一命名约束。
- 新增测试、专题报告、参考资料、CSV、审计模板、结构图及 FRACAS job，不制定生产 hardlink policy。

- 56.361 专项 CI [Run #49326374984 / job 151783229565](https://github.com/rexyll/RobotServoSystem/actions/runs/49326374984/job/151783229565)：Ubuntu 26.04.1 / CPython 3.15.2，2/2 测试成功；验证 BENEATH|NO_XDEV 下的 hardlink inode 别名边界及别名 flock 冲突。Safety Audit 2/2；FRACAS 矩阵记录时仍有 14 个 job 未完成。


## 56.362 Linux fs.protected_hardlinks 权限规则
- 新增 root harness + nobody 子进程的权限测试，仅读取当前 fs.protected_hardlinks；启用值为 1 时验证 owner match、非 owner 读写权限、setuid/setgid 特殊位及 CAP_FOWNER 例外。系统设置为 0 时 skip，不改变 sysctl。
- 新增 linkat(dirfd) 测试、研究报告、内核手册参考、CSV、审计模板、策略流程图和 FRACAS 专项 job；不把内核 sysctl 当成生产文件 provenance 的完整保证。

- 56.362 专项 CI [Run #49327526954 / job 151787351894](https://github.com/rexyll/RobotServoSystem/actions/runs/49327526954/job/151787351894)：Ubuntu 26.04.1 / CPython 3.15.2，4/4 测试成功；确认 protected_hardlinks=1 条件下的 owner、读写权限、setid mode 与 CAP_FOWNER 判定。Safety Audit 2/2；FRACAS 矩阵记录时仍未结束。


## 56.363 Linux fs.protected_symlinks 跟随权限规则
- 新增 root harness + nobody/daemon 降权子进程测试，仅读取当前 fs.protected_symlinks；启用值为 1 时验证 follower UID 匹配 link owner、link owner 匹配 parent directory owner 的允许路径，以及三方不匹配时 EACCES。
- 验证限制仅作用于 sticky + world-writable 目录；非 sticky 或非 world-writable 的对照目录允许跟随。通过继承 directory fd 执行 openat 访问，不绕过该内核策略。
- 新增测试、专题报告、proc_sys_fs(5)/credentials(7)参考、CSV、审计模板、策略流程图和 FRACAS 专项 job；不修改 sysctl 或生产权限策略。

- 56.363 专项 CI [Run #49328311338 / job 151790166062](https://github.com/rexyll/RobotServoSystem/actions/runs/49328311338/job/151790166062)：Ubuntu 26.04.1 / CPython 3.15.2，4/4 测试成功；确认 protected_symlinks=1 的 follower/link/parent UID 条件，以及 sticky+world-writable 目录约束。Safety Audit 2/2；FRACAS 矩阵记录时仍未完成。


## 56.364 Linux protected_symlinks 的 FSUID / EUID 区分
- 新增 root harness 子进程实验：固定 RUID=nobody、EUID=daemon、saved UID=nobody，仅切换 FSUID；FSUID=nobody 时可跟随由 nobody 持有的 symlink，FSUID=daemon 时返回 EACCES。
- 子进程通过 /proc/self/status 核实 UID 四元组，并经同一 directory fd 相对打开同一 symlink；实验证明 protected_symlinks 的 owner exception 应按 FSUID 判断，不能简化为 EUID。
- 新增测试、专题报告、credentials(7)/setfsuid(2)/proc_sys_fs(5)参考、CSV、审计模板、时序图和 FRACAS job；仅研究语义，不推荐生产程序滥用 setfsuid。

- 56.364 专项 CI [Run #49329235624 / job 151793474252](https://github.com/rexyll/RobotServoSystem/actions/runs/49329235624/job/151793474252)：Ubuntu 26.04.1 / CPython 3.15.2，2/2 测试成功；固定 EUID、切换 FSUID 后 protected_symlinks 跟随决策发生变化，确认内核按 FSUID 而非 EUID 判定 owner exception。Safety Audit 2/2；FRACAS 矩阵记录时仍执行中。


## 56.365 Linux protected_regular / protected_fifos 与 O_CREAT
- 新增 root harness + nobody/daemon 降权子进程测试，仅读取 protected_regular 与 protected_fifos 当前 0/1/2 值；验证 sticky world-writable 与 group-writable 目录范围、target owner/caller/dir owner 例外及 EACCES。
- 对照不带 O_CREAT 的现存对象打开、O_CREAT|O_EXCL 的 EEXIST 与新路径创建；FIFO 用 parent reader fd 排除无 reader 导致的 ENXIO。所有操作经继承 directory fd 执行。
- 新增测试、专题报告、kernel sysctl/open(2) references、CSV、审计模板、策略流程图和 FRACAS 专项 job；不修改 sysctl 或生产 sidecar 创建策略。

- 56.365 专项 CI [Run #49330425084 / job 151797742859](https://github.com/rexyll/RobotServoSystem/actions/runs/49330425084/job/151797742859)：Ubuntu 26.04.1 / CPython 3.15.2，5/5 测试成功；覆盖 protected_regular/protected_fifos 对 O_CREAT 的 owner 与目录 mode 规则、O_EXCL/EEXIST 和 no-O_CREAT 对照。Safety Audit 2/2；FRACAS 矩阵记录时仍未完成。


## 56.366 Linux O_TMPFILE 匿名 inode 生命周期与 linkat 发布
- 新增测试验证 O_TMPFILE 初始 st_nlink=0、目录中不可见、最后一个 fd 关闭后消失；不带 O_EXCL 时可通过 AT_EMPTY_PATH（需 CAP_DAC_READ_SEARCH）或 /proc/self/fd + AT_SYMLINK_FOLLOW 发布为同一 inode。
- 验证 O_TMPFILE|O_EXCL 禁止后续链接，目标名已存在时 linkat 返回 EEXIST 且不覆盖旧内容；新名称发布成功。测试不代表生产 checkpoint publisher 已采用该模式。
- 新增测试、专题报告、open(2)/linkat(2)参考、CSV、审计模板、流程图及 FRACAS 专项 job。


## 56.366 Linux O_TMPFILE 匿名 inode 生命周期与 linkat 发布 — CI 实际验收
- FRACAS Run [#49331642228](https://github.com/rexyll/RobotServoSystem/actions/runs/49331642228) 的专项 job [151802151308](https://github.com/rexyll/RobotServoSystem/actions/runs/49331642228/job/151802151308) 成功：Ubuntu runner / CPython 3.15.2，5/5 测试通过（`Ran 5 tests`、`OK`）。
- Safety Audit Run [#49331642479](https://github.com/rexyll/RobotServoSystem/actions/runs/49331642479) 的 2/2 jobs 成功。
- FRACAS 总 workflow 结果为 failure，因为无关的 macOS synthetic numerical observation job [151802150162](https://github.com/rexyll/RobotServoSystem/actions/runs/49331642228/job/151802150162) 被取消；O_TMPFILE 专项 job 本身成功，不把专项通过误写成整轮通过。

## 56.367 O_TMPFILE 创建期元数据继承与 linkat 目标目录边界
- 新增 Linux root harness：比较无 default ACL 时 O_TMPFILE 与 O_CREAT 的 mode/umask；比较有 default ACL 时继承 access ACL、umask 忽略及 mode 上限；验证 setgid 父目录 GID 继承。
- 创建 source/destination 两个不同 setgid GID 与 default ACL 的目录；验证 linkat 后仍是同一 inode，UID/GID/mode/access ACL 保持创建期值，目标目录 default ACL 不重新应用。
- 新增测试、专题报告、CSV 矩阵、审计清单、流程图及 FRACAS 专项 CI job。仅为 Linux/POSIX 独立验证，不修改生产 publisher、checkpoint schema、锁协议或伺服算法。


## 56.367 O_TMPFILE 创建期元数据继承 — CI 实际验收
- FRACAS Run [#49450746024](https://github.com/rexyll/RobotServoSystem/actions/runs/49450746024) success；专项 job [152223287750](https://github.com/rexyll/RobotServoSystem/actions/runs/49450746024/job/152223287750) 在 Ubuntu 26.04.1 / CPython 3.15.2 运行 3 项测试，`Ran 3 tests`、`OK`。
- 56.366 O_TMPFILE 生命周期专项 job [152223287638](https://github.com/rexyll/RobotServoSystem/actions/runs/49450746024/job/152223287638) success；同一 FRACAS workflow 全部成功。
- Safety Audit Run [#49450746040](https://github.com/rexyll/RobotServoSystem/actions/runs/49450746040) success。

## 56.368 Linux O_TMPFILE/linkat 跨文件系统 EXDEV 与失败恢复
- 新增独立 Linux 测试：自动选择 O_TMPFILE-capable 源 mount 与不同 st_dev 目标 mount；验证 linkat 返回 EXDEV、匿名 inode 仍可读且 st_nlink=0、目标目录不产生项。
- 验证同一 fd 可在源 mount 内重试发布成功；若 EXDEV 后关闭最后一个 fd，未发布 inode 随之丢弃。
- 新增专题报告、测试脚本、CSV、流程图、审计清单、man-pages 来源登记及 FRACAS job；未修改生产 publisher、checkpoint schema、锁协议或伺服算法。


## 56.368 O_TMPFILE/linkat 跨文件系统 EXDEV — CI 实际验收
- 提交 [d43eafc68dda6e576d623b452f1521d2f28d882d](https://github.com/rexyll/RobotServoSystem/commit/d43eafc68dda6e576d623b452f1521d2f28d882d) 的专项 job [152234988207](https://github.com/rexyll/RobotServoSystem/actions/runs/49454209448/job/152234988207) success：3/3 tests OK。
- Safety Audit Run [#49454209334](https://github.com/rexyll/RobotServoSystem/actions/runs/49454209334) success。
- FRACAS 总 workflow [#49454209448](https://github.com/rexyll/RobotServoSystem/actions/runs/49454209448) 在记录时仍有其它并行 jobs 运行/排队；仅宣告 56.368 专项 job 通过。


## 56.369 O_TMPFILE/linkat 同一 st_dev、不同 bind mount EXDEV
- 根据 Linux linkat(2) 与 mount(2) 语义，新增隔离 mount namespace 的 bind-mount 专项探针；比较目录 fd 的 st_dev 与 /proc/self/fdinfo mnt_id，验证 same-device/different-mount 下 linkat 仍返回 EXDEV。
- 测试会在独立子进程 mount namespace 内执行 MS_PRIVATE 与 bind mount；环境不具备权限时显式 skip，不把 skip 当作通过。
- 新增探针、专题报告、CSV、流程图、审计清单、mount(2)/mount_namespaces(7)来源登记及 FRACAS 专项 CI job。远程实际运行结果待补录。


## 56.369 O_TMPFILE/linkat same-device bind-mount EXDEV — CI 实际验收
- FRACAS Run [#49454604967](https://github.com/rexyll/RobotServoSystem/actions/runs/49454604967) 专项 job [152236325530](https://github.com/rexyll/RobotServoSystem/actions/runs/49454604967/job/152236325530) success；测试用例 `test_same_device_distinct_bind_mounts_reject_linkat_with_exdev` 明确执行成功，非 skip。
- 在私有 mount namespace 内建立 bind mount，验证目录 fd 的 st_dev 相同、mount ID 不同；linkat 返回 EXDEV，源匿名 inode保持 st_nlink=0。

## 56.370 O_TMPFILE → linkat staging → renameat2 原子发布
- 新增 Linux 专项测试：staging 中间名称可见、renameat2(flags=0) 原子替换、旧 reader fd 保持旧 inode、RENAME_NOREPLACE EEXIST 与重试、30 次替换期间并发读者只观察完整 generation。
- 本地测试 3/3 通过；新增专题报告、CSV、流程图、审计清单、rename(2)/fsync(2)来源登记及 FRACAS 专项 job。未将运行时原子性等同于崩溃持久性。


### 56.370 CI 状态（提交 `4d6a0525edac4c54f79dac2716ce6f60a249bd18`）
- Safety Audit Run [#49455780719](https://github.com/rexyll/RobotServoSystem/actions/runs/49455780719)：2/2 jobs success。
- FRACAS Run [#49455780746](https://github.com/rexyll/RobotServoSystem/actions/runs/49455780746)：执行/排队中；专项 job [152240311214](https://github.com/rexyll/RobotServoSystem/actions/runs/49455780746/job/152240311214) 当前 queued。未将远程专项测试提前标记为通过。


### 56.370 FRACAS 专项 CI 实际验收
- FRACAS Run [#49455780746](https://github.com/rexyll/RobotServoSystem/actions/runs/49455780746) 专项 job [152240311214](https://github.com/rexyll/RobotServoSystem/actions/runs/49455780746/job/152240311214) success；Ubuntu / CPython 3.x，`Ran 3 tests`、`OK`。
- Safety Audit Run [#49455780719](https://github.com/rexyll/RobotServoSystem/actions/runs/49455780719) success：2/2 jobs。
- FRACAS 总 workflow 仍有其他作业排队/运行；本记录仅确认 56.370 专项 job 通过。


## 56.371 O_TMPFILE/linkat staging 的 SIGKILL 崩溃窗口与恢复
- 子进程在 O_TMPFILE payload 写入并 fsync、linkat staging 成功后暂停；父进程在 renameat2 前发送 SIGKILL 并 wait/reap。
- 本地 Linux 3/3 测试通过：stage inode/内容/SHA-256 保留、final 旧 inode 不变；校验后可显式 rename 恢复；失主进程回收后可按精确 inode/摘要清理；摘要不匹配则拒绝提升并保留现场。
- 新增专项测试、报告、CSV、Mermaid 图、审计清单和 SRC-01-1168/1169 来源登记。
- 仅验证用户进程 SIGKILL，不代表 kernel crash 或掉电持久性；未修改生产 publisher、checkpoint schema、锁协议或伺服算法。


## 56.372 renameat2 成功后、目录 fsync 前 SIGKILL 与幂等恢复
- 子进程完成 O_TMPFILE 写入/fsync、linkat staging 和 renameat2 后，在任何父目录 fsync 前暂停；父进程注入 SIGKILL。
- 本地 Linux 2/2 通过：最终名仍指向新 inode、staging 已消失、旧 reader fd 仍引用旧 inode；通过 inode/大小/SHA-256 识别已完成发布，摘要篡改后拒绝判定成功。
- 恢复方可在校验 final 后补做 fsync(directory_fd)。本轮是进程级故障注入，不是掉电持久性测试。
- 研究资料提交 `cc94eec4fc3a2703545a69f85af7cab530d1d456`；摘要分支测试修正提交 `61587edc138e14179c91aef4242a1cb915a7df57`，确保损坏 payload 长度不变、实际触发 SHA-256 校验。FRACAS Run [49457718716](https://github.com/rexyll/RobotServoSystem/actions/runs/49457718716) 专项 job [152246816459](https://github.com/rexyll/RobotServoSystem/actions/runs/49457718716/job/152246816459) success：Ubuntu / CPython 3.15.2，2/2 tests OK；FRACAS 总 workflow 仍有其他矩阵 jobs 排队，不宣称全局完成。


## 56.373 renameat2 成功后目录 fsync EIO/ENOSPC 与重试恢复
- 在 renameat2 成功后，通过测试包装层注入 directory fsync EIO、ENOSPC；验证 final 仍在运行时可见、staging 已消失、旧 reader fd 保持旧 inode，进程 SIGKILL 不触发回滚。
- 恢复方先核对 final dev/inode、size、SHA-256 和 transaction 关联，再重试目录 fsync；同长度篡改 final 时 fail closed。
- 本地 Linux 2/2 测试通过（覆盖 EIO、ENOSPC 与摘要拒绝子场景）；注入错误为合成 errno，不是真实存储设备故障。FRACAS Run [49458240277](https://github.com/rexyll/RobotServoSystem/actions/runs/49458240277) 专项 job [152248562653](https://github.com/rexyll/RobotServoSystem/actions/runs/49458240277/job/152248562653) success：Ubuntu / CPython 3.15.2，2/2 tests OK；覆盖 EIO、ENOSPC 及摘要拒绝路径。
- 新增专项报告、测试、CSV、Mermaid 图、审计清单，并扩展 SRC-01-1167 的错误语义登记。


## 56.374 O_TMPFILE staging 与 final 的双目录 fsync 顺序
- 区分 durable-stage 与 final-only 两种发布承诺：前者要求 linkat 后、rename 前先 fsync 目录；rename 后再 fsync 目录；后者不承诺中间 staging 名具备崩溃持久性，只请求最终名称同步。
- 本地 Linux 3/3 测试通过：调用顺序、stage fsync EIO 阻止 rename、同步重试成功后继续；final-only 路径只执行 rename 后目录同步。
- 测试仅验证本地调用顺序与错误门控，不是 kernel crash 或掉电测试；未修改生产 publisher 或 Taskplan.md 冻结基线。
- 新增专题报告、测试、CSV、Mermaid 图和审计清单。


## 56.375 O_TMPFILE 跨目录 rename 的双目录 fsync
- staging 与 final 放在同一文件系统的两个目录；durable-stage 先 fsync staging 目录，再执行跨目录 renameat2；rename 后先 fsync final 目录，再 fsync staging 源目录。
- 本地 Linux 3/3 通过：pre-rename staging sync 失败阻止 rename；post-rename final sync 失败则暂缓 source removal sync；目标重试成功后再同步源目录。
- 目标优先/源目录后同步是本项目选定的恢复策略，不是所有文件系统上的掉电原子保证；未做 kernel crash/掉电实验。
- 新增专题报告、测试脚本、CSV、流程图、审计清单。


## 56.376 跨目录 rename 后源目录同步失败与 stale staging 去重
- final 目录同步成功、staging 源目录同步注入 EIO 后，先验证 final，再处理可能残留的 stage。
- 同 dev/inode、size、SHA-256 的 alias 只 unlink 并同步源目录；不同 inode/摘要不符的候选保留；final 摘要不符时不清理 stage。
- 本地 Linux 3/3 通过。stale alias 通过硬链接合成，用于测试恢复判定，不是实际掉电/journal replay。
- 新增报告、测试、CSV、Mermaid 图和审计清单。


## 56.377 跨目录 RENAME_NOREPLACE 冲突与并发仲裁
- final 已存在时，renameat2(RENAME_NOREPLACE) 返回 EEXIST，旧 final 不变，候选 stage 保留并可按授权策略重试。
- 两个 publisher 并发争抢同一个空 final 名，内核仲裁后恰好一个成功、另一个 EEXIST；失败者 staging 保留。
- 本地 Linux 2/2 通过。仅验证本地同挂载文件系统；NFS RPC 不确定提交不在测试范围。
- 新增报告、测试脚本、CSV、Mermaid 图、检查清单，并扩展 SRC-01-1166 来源登记。


## 56.378 linkat(stage, final) no-overwrite 发布备选
- 验证 linkat 在 final 已存在时返回 EEXIST、不覆盖 final 且保留 stage；final 不存在时创建与 stage 同 inode 的第二个名字。
- final 目录 fsync 成功后再 unlink stage 并 fsync staging 目录；并发场景中两个 publisher 同时 link 到同一个 final，内核只允许一个成功，另一个 EEXIST。
- 本地 Linux 3/3 通过；只适用于支持硬链接、同一 mounted filesystem 的合规文件对象，不能当作 RENAME_NOREPLACE 的通用替代。
- 新增专题报告、测试、CSV、Mermaid 图、审计清单；扩展 SRC-01-1168 来源。


## 56.379 linkat final 创建后目录同步错误与恢复
- 子进程完成 durable-stage、linkat(stage, final) 后，注入 final-directory fsync EIO 并 SIGKILL；恢复时区分 final 同 inode、final 缺失、final 被不同 inode 占用三种状态。
- 同 inode 时先重试 final dirfsync，成功后再 unlink stage 并同步 staging dir；final 缺失时从已验证 stage 重新 linkat；final 冲突时保留双方并 fail closed。
- 本地 Linux 3/3 通过；EIO 和“final 缺失的恢复命名空间”均为合成场景，不是实际掉电/journal replay。
- 新增报告、测试脚本、CSV、Mermaid 图和检查清单。


## 56.380 linkat 错误后的结果不确定性与 inode 对账
- 针对 NFS man-pages 明确记录的 linkat 返回码可能不准确边界，建立恢复侧检查：final 与 stage 同 inode/摘要表示操作已应用；final 不存在表示当前未观察到链接、可在锁内重试；final 不同 inode 则为冲突。
- 本地 Linux 3/3 通过；“操作已应用但应答丢失”及 EIO 均为合成模型，不是真实 NFS server crash/RPC fault。
- 新增报告、测试、CSV、Mermaid 图和检查清单。


## 56.381 fd-pinned linkat 源对象与 staging 路径替换防护
- 用 O_PATH|O_NOFOLLOW 从可信 staging dirfd 打开并 fstat 固定源 inode；随后将 staging 路径替换为普通文件或符号链接，再通过 /proc/self/fd/N + AT_SYMLINK_FOLLOW 创建 final。
- 本地 Linux 3/3 通过：final 始终指向最初 pinned inode；final 已存在时 EEXIST，不覆盖。
- 需拒绝 O_PATH fd 指向的非普通文件；依赖 /proc/self/fd；目录权限与锁仍必需，不能将其视为完整的所有 TOCTOU 防护。
- 新增报告、测试、CSV、流程图、检查清单和 SRC-01-1170 open(2)。


## 56.382 staging 清理的 quarantine-before-unlink 防护
- 先验证 final，再通过 renameat2(RENAME_NOREPLACE) 将 staging 当前目录项移入服务私有 0700 quarantine。
- fsync quarantine 与 staging 两个父目录后，以 O_PATH|O_NOFOLLOW + fstat 核验普通文件类型和 dev/inode，再校验 size/SHA-256 与 final 身份；仅匹配对象才 unlink，随后 fsync quarantine 目录。
- 本地 Linux 6/6 通过：可信 stage 清理、普通文件替换保留、symlink 替换不跟随、隔离区名称 EEXIST、final 身份冲突、隔离区同步错误保留。
- 依赖排他锁和目录权限；不防御有权写入 quarantine 的同 UID 恶意进程，也不是掉电测试。
- 新增报告、测试脚本、CSV、Mermaid 图与检查清单。


## 56.383 quarantine 中间态的幂等恢复
- 恢复进程识别已移入 quarantine、但尚未 unlink 的 staging 项；先验证 final 与 quarantine inode/hash，再同步两个父目录，最后 unlink quarantine 项并再次同步。
- 覆盖目录同步错误后重试、quarantine inode 冲突、final 不匹配、stage 同 inode alias 重新出现，以及 stage/quarantine 均缺失时的 ALREADY_CLEANED 判定。
- 本地 Linux 6/6 通过；同步错误和重复目录项为合成恢复状态，不是实际掉电/journal replay。
- 新增报告、测试、CSV、Mermaid 图和检查清单。


## 56.384 quarantine 恢复 worker 的 flock 串行化
- 两个 recovery worker 对同一 quarantine transaction 并发时，各自独立打开同一 sidecar lock inode 并取得 flock(LOCK_EX)；一个完成清理，另一个锁内重读后返回 ALREADY_CLEANED。
- lock pathname 被替换为 symlink 时，O_NOFOLLOW 拒绝跟随；持锁进程 SIGKILL 后，内核关闭 fd 并释放 flock，新 worker 可用 LOCK_EX|LOCK_NB 获取。
- 本地 Linux 3/3 通过；flock 是 advisory，依赖所有参与者遵守同一锁协议；O_NOFOLLOW 不阻止普通文件被换 inode，生产需保护 lock parent 并核验 lock inode。
- 新增报告、测试、CSV、Mermaid 图和审计清单。


## 56.385 sidecar flock lock inode 锚定与 split-lock 防护
- worker 通过受信任 lock dirfd + O_NOFOLLOW 打开 sidecar，对返回 fd fstat；仅当类型、owner、mode、dev/inode 与可信锚点一致时才 flock 同一 fd。
- pathname 被替换为内容相同但 inode 不同的普通文件时返回 LOCK_IDENTITY_MISMATCH；symlink 被 O_NOFOLLOW 拒绝；已打开 fd 仍固定原 inode。
- 本地 Linux 4/4 通过；未覆盖恶意同 UID 重写受控 lock directory、分布式锁或 NFS/SMB 锁语义。
- 新增报告、测试、CSV、Mermaid 图、检查清单及 SRC-01-1171 flock(2) 来源登记。


## 56.386 lock directory dirfd 锚定与目录路径替换防护
- 使用可信 parent dirfd 相对打开 lock directory，并核验其 dev/inode；再用已验证的 lock-directory dirfd 打开 sidecar lock、核验 lock inode，并在同一 fd 上 flock。
- 本地 Linux 4/4 通过：正确目录链、同内容替换目录拒绝、symlink 替换拒绝、parent pathname 替换后 pinned dirfd 仍指向原目录。
- 更高层 parent dirfd 本身必须来自可信 bootstrap；inode 锚点需有明确生命周期，不能把未验证 pathname 当作信任根。
- 新增专题报告、测试脚本、CSV、Mermaid 图、审计清单及 SRC-01-1172 openat/dirfd 来源登记。


## 56.387 lock namespace guard 与 generation 轮换协议
- worker 在整个 checkpoint 临界区持有 namespace guard 共享 flock；rotator 必须取得排他 flock 后才能切换 active generation。
- 新 generation 目录、sidecar lock 先创建并 fsync，再原子更新 active-generation manifest；旧 generation 暂时保留。
- 只有目录存在但 manifest 尚未切换时，worker 仍使用旧 generation，不扫描目录或自动选择 orphan。
- 本地 Linux 4/4 通过，覆盖共享锁阻止轮换、正常代际切换、未发布 orphan 忽略、active 目录 inode 替换拒绝。
- 本轮未验证 manifest 切换中途 kernel crash/掉电恢复；未修改生产 publisher。
- 新增专题报告、测试、CSV、Mermaid 图和检查清单。


## 56.388 lock generation active manifest 中断恢复
- 在 generation 2 目录/sidecar 已建立并同步后，分别注入 manifest rename 前和 rename 后、root directory fsync 前的 SIGKILL。
- rename 前中断：active manifest 仍指向 generation 1；generation 2/temp manifest 只视为 orphan，不自动提升。
- rename 后中断：active manifest 指向 generation 2；恢复方核验 directory/sidecar dev/inode 后补做 root directory fsync，不回退旧 generation。
- 本地 Linux 4/4 通过；EIO 为合成注入，未模拟 kernel crash/journal replay/掉电。
- 新增专题报告、测试脚本、CSV、Mermaid 图和恢复清单。


## 56.389 immutable lock generation 安全回收与 quarantine 恢复
- 旧 generation 仅在 namespace LOCK_EX、active manifest/active directory/sidecar 身份通过校验、候选 generation 低于 active、候选 sidecar 可取得 LOCK_EX 时才允许回收。
- 使用锚定 quarantine dirfd + renameat2(RENAME_NOREPLACE) 先隔离，再同步 root/quarantine 目录；隔离后只允许删除固定 sidecar 内容，额外文件或 symlink 保留，不递归遍历。
- 中断后通过 active manifest、quarantine inode 与可信 generation inventory 幂等恢复；ALREADY_CLEANED 需确认源/隔离两路径均不存在。
- 本地 Linux 9/9 测试通过；隔离中间态由确定性测试构造，不代表真实 kernel crash/journal replay 或掉电恢复。
- 新增专题报告、测试脚本、CSV、Mermaid 图与审计清单。


## 56.390 immutable lock-generation registry 持久化快照
- 新增单文件 registry v2：revision、namespace guard inode 锚点、active generation、全部 retained/active generation directory/sidecar inode 身份和 SHA-256 摘要同一快照保存。
- rotation 在 namespace guard LOCK_EX 下执行；generation 内容/目录先同步，临时 registry 文件 fsync 后原子 replace，最后 fsync root directory。
- SIGKILL 在 replace 前：旧 registry 仍权威，新 generation/temp 未登记，GC 忽略 orphan；replace 后、root fsync 前：新 registry 运行时可见，恢复校验身份后补做 root fsync，不回滚 active。
- GC 持同一排他 guard，只枚举 registry 登记的 retained entries；registry/guard/active identity 校验失败则 fail closed。
- 本地 Linux / CPython 3.13.5 研究原型 7/7 测试通过；py_compile 与 ResourceWarning 严格检查通过。SHA-256 是无密钥摘要，不是认证；未做 kernel crash/掉电测试。
- 新增专题报告、测试脚本、CSV、Mermaid 图、审计清单和 SRC-01-1173。


## 56.391 immutable lock-generation 未提交 orphan 的配对识别与 quarantine 恢复
- 严格配对当前 registry revision R 与临时 R+1 快照：校验 guard inode、旧 inventory 精确状态转换、唯一新 active generation 的目录/sidecar inode、owner/mode/content 与 sidecar flock。
- 不 promote 未提交快照；先将临时 registry 隔离到 quarantine，再隔离 orphan generation；每步同步 root/quarantine directory。
- 只删除经 inode 核验的固定 sidecar；发现额外文件或 symlink 时保留整个隔离目录；sidecar unlink 后的空目录可幂等续清。
- 本地 Linux/CPython 3.13.5 9/9 通过；三个真实子进程 SIGKILL 中断点均在 namespace LOCK_EX 持有时注入。未做 kernel crash/journal replay/掉电测试。
- 新增专题报告、测试脚本、CSV、Mermaid 图、检查清单；FRACAS 专项 CI 待验收。


## 56.392 lock-generation revision 外部单调 witness 与 registry 回滚检测
- 使用独立逻辑 witness 模拟 revision 外部单调值，验证正常提交、witness 前后 SIGKILL、旧但 SHA 有效的 registry 回滚、counter 领先/落后/gap 与 prepared snapshot 损坏。
- 本地 Linux/CPython 3.13.5 9/9 通过；同 revision sidecar 内容被改写的负向边界也通过，证明 revision witness 不等于内容认证。
- TCG TPM 2.0 Library Version 185（2026-03-12）确认 TPMA_NV_COUNTER/TPM2_NV_Increment 语义；严格逐次提交应选 TPMA_NV_ORDERLY=CLEAR。TPM raw counter 起值不等于 registry revision，未来 registry v3 应保存 NV Index Name 与 last raw counter value。
- 仅为 file-backed 逻辑 witness 模型，未连接 TPM 硬件；未修改生产 registry v2、checkpoint publisher 或冻结 Taskplan.md。
- 新增专题报告、测试脚本、CSV、Mermaid 图、检查清单及 SRC-01-1174/1175；FRACAS 专项 CI 待验收。


## 56.393 lock-generation registry HMAC 内容认证与 TPM 密钥保护
- 为 registry v2 增加研究用 authenticated envelope：HMAC-SHA-256 覆盖 canonical registry、算法、key ID、TPM NV Index Name 与 raw counter binding；prepared snapshot 同样认证。
- 本地 Linux 11 项测试覆盖同 revision 篡改、prepared 篡改、key/NV identity 绑定、严格 canonical JSON、大消息 1024-byte chunk HMAC 等价性，以及旧的合法 HMAC snapshot 仍需外部 monotonic witness 阻止回放。
- TPM 规范核验：TPM2_HMAC/Start 的 keyed-hash object 需 sign set / restricted clear；大消息采用 HMAC sequence，TPM v185 保证 SequenceUpdate 至少 1024 octets。
- 未连接真实 TPM；file-backed key 是测试 fixture，不能作为硬件 key protection 或真实 anti-rollback 证据；不修改生产 registry v2 或 Taskplan.md。


## 56.394 HMAC key 轮换、旧密钥保留验证与安全撤销
- 研究 K1→K2 事务：K2 新 key object / 新 Name、pending、prepared envelope 同步、witness +1、registry replace、K2 active / K1 verify-only。
- 验证 witness 前后中断、K2 缺失 fail closed、不回退 K1 签名、replace 后状态重建、valid old K1 snapshot replay 仍被 monotonic witness 拦截。
- 本地 Linux 10/10 通过；py_compile 与 ResourceWarning 严格模式通过。
- TPM2_ObjectChangeAuth 仅改变对象 authorization，不替代 HMAC key material；真实轮换应创建新 keyed-hash object 并采用 TPM 返回的新 Name。未连接真实 TPM。
- 新增报告、测试、CSV、Mermaid 图、检查清单、TPM key lifecycle 来源说明及 SRC-01-1180/1181；FRACAS 专项 CI 待验收。


## 56.395 TPM2_Clear / TPM 更换与 registry 灾难恢复
- 区分普通 Startup、TPM2_Clear 和 TPM replacement：transient handle 清理、SPS/EPS persistent objects、PPS/platform objects 及 TPMA_NV_PLATFORMCREATE NV index 的生命周期不同。
- 本地 Linux 10/10 通过：owner key 和 owner-created NV 被 Clear 影响；platform-created NV 可保留但 owner key 丢失时仍 fail closed；TPM replacement / EK mismatch 拒绝自动信任。
- 新增独立离线恢复授权模型，绑定旧 snapshot digest、旧 TPM/NV 身份、新 EK/NV/key identity 与 recovery epoch；缺少授权或 permit replay 时拒绝迁移。
- 所有 TPM behavior 由测试替身模拟，未连接真实 TPM、未执行真实 Clear / attestation / NV 命令。
- 新增专题报告、测试、CSV、Mermaid 图、检查清单、TPM 官方说明与 SRC-01-1182 至 1184；FRACAS 专项 CI 待验收。


## 56.396 TPM persistent handle 定位语义与 object Name 核验
- persistent handle 只是 TPM NV 对象 locator；对象被 evict 后 handle 可重新分配。普通 Startup 刷新 transient context，但 persistent object 保留。
- 启动恢复时必须验证 TPM 实际 ReadPublic 的 Name、Qualified Name、public area 和 hierarchy，并另行核对 TPM device identity 与 NV witness。
- 原 handle 被其他对象占用、对象缺失或同一 identity 多重匹配均 fail closed；唯一匹配对象移动到新 handle 时才允许在 namespace guard 下更新 locator。
- 本地 Linux / CPython 3.13.5 10/10 通过；FakeTPM 的 Name/QName 和 device identity 是测试替身，不是真实 TPM Name 计算或 EK attestation。
- 新增专题报告、测试、CSV、Mermaid 图、检查清单和 tpm2-tools 官方说明；来源 SRC-01-1185/1186。


## 56.397 swtpm / tpm2-tools 命令级 persistent handle 验证
- 在独立 swtpm state 与 TCTI socket 中实际执行 TPM2_CreatePrimary/Create/Load/EvictControl/ReadPublic/Shutdown/Startup/GetCapability。
- 验证 Startup 清除 transient handles、persistent object 仍可读且 Name 稳定；evict 后同一个 numeric handle 可被另一个 object 重用但 Name/QName 改变；已占用槽位拒绝覆盖。
- 本地容器缺少 swtpm/tpm2-tools，py_compile 通过、命令级 3 项本地 skip；CI Ubuntu 24.04 安装依赖并设置 REQUIRE_SWTPM=1 强制运行。软件模拟器不是实机 TPM/HIL。
- 新增专题报告、集成测试、CSV、流程图、检查清单、官方说明与 SRC-01-1187–1190。


## 56.398 swtpm TPM NV Counter revision witness 命令级验证
- 新增 swtpm/tpm2-tools NV 命令级测试：8-byte nt=counter、TPMA_NV_ORDERLY CLEAR、increment exact +1、错误 auth 不递增、ordinary index 拒绝 increment、Shutdown/Startup + simulator process restart 值保持，以及 undefine/redefine 防回滚。
- 本地环境未安装 swtpm/tpm2-tools/TCTI；本地命令级测试按依赖缺失 skip，不宣称已通过。FRACAS Ubuntu 24.04 job 安装依赖并设 REQUIRE_SWTPM=1，缺依赖或 skip 会失败。
- swtpm/libtpms 仅为软件模拟器，不等价于物理 TPM 掉电、NV endurance、EK attestation 或硬件防篡改测试。
- 新增专题报告、测试脚本、CSV、Mermaid 图、检查清单、官方来源说明及 SRC-01-1192/1193。
