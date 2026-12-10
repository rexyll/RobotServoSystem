# 伺服电机热模型 Bootstrap checkpoint 单写者锁规范 v1

## 目的
防止多个 CLI 进程并行恢复或更新同一个增量 Bootstrap checkpoint，造成 attempt 丢失、PRNG 状态覆盖或统计结果不可复现。

## 锁对象与身份
- 对 checkpoint 路径 P，先计算 Path(P).expanduser().resolve(strict=False) 得到规范绝对路径 P_c，再使用持久 sidecar P_c.lock。
- 相对路径以进程当前工作目录为基准；~ 展开为用户主目录；. / .. 段及已存在路径组件中的符号链接被解析。
- CLI在加锁前将checkpoint参数替换为 P_c；checkpoint load/save辅助函数也执行同样规范化。因此锁、读取、原子替换和结果中报告的checkpoint路径指向同一身份。
- cooperating processes 即使使用相对/绝对路径、父目录折叠或符号链接别名，也会在稳定路径拓扑下竞争同一个 sidecar。
- lock 文件以 `O_CREAT | O_RDWR` 创建，权限设置为 0600。
- 不删除或替换 lock 文件。文件存在不等于锁仍被持有；内核文件锁才是权威占用状态。
- 获取阶段比较已打开fd与路径的 `st_dev/st_ino`，并拒绝符号链接/非普通文件；在加锁前、加锁后和元数据fsync后做身份检查。

## 获取、持有和释放
1. 在读取/创建 checkpoint 之前打开 sidecar。
2. 以 `fcntl.flock(fd, LOCK_EX | LOCK_NB)` 获取非阻塞排他 advisory lock。
3. 获取失败且 errno 为 EACCES/EAGAIN/EWOULDBLOCK 时，立即中止本次运行；不得读取或修改正式 checkpoint。
4. 获取成功后写入诊断元数据：format、format_version、pid、hostname、started_at_utc、run_definition_sha256；写入后 fsync。
5. 锁覆盖 checkpoint load/create、所有 Bootstrap/profile 评估、周期保存、异常保存、完成状态保存及结果输出。
6. 所有成功/异常路径都显式 LOCK_UN 并关闭 fd；进程异常退出时由操作系统在描述符关闭后释放。
7. sidecar 保留。旧 PID 信息仅为历史诊断数据，不代表占用状态。

## 不支持/未验证边界
- Python `fcntl` 为 Unix 接口；使用 checkpoint 的持久运行仅在支持 `fcntl.flock` 的平台上可用。无 checkpoint 模式不受此限制。
- advisory lock 只约束遵守协议的参与者。手工工具或其他程序可忽略该锁。
- 未验证 NFS、SMB/CIFS、容器跨主机共享卷或多主机部署的锁一致性。
- 硬链接、bind mount/不同挂载命名空间等并不由 Path.resolve 识别为同一文件身份；本协议不保证这些别名之间的互斥。
- 规范化时解析已存在的符号链接组件；若外部进程在运行中替换目录/符号链接拓扑，或并发创建同名符号链接，仍存在文件系统命名空间竞态，不构成对抗性路径安全机制。
- 本地测试覆盖相对/绝对/..路径、checkpoint末端符号链接、父目录符号链接和真实CLI跨别名竞争；不代表Windows、网络文件系统或跨主机部署已验证。
- 本协议不是分布式锁、租约或崩溃恢复协调服务。

## 诊断元数据 Schema
使用 `schemas/servo-motor-thermal-profile-bootstrap-lock-v1.schema.json`。锁文件可在释放后继续包含最后一位持有者元数据，不能用它判定锁状态。


## 端到端双进程竞争验收（56.225）
- 自动化测试通过真实CLI入口启动两个独立进程，共享同一checkpoint路径。
- Owner取得锁并将checkpoint保存为IN_PROGRESS后暂停；竞争CLI必须立即失败，不得改变checkpoint内容或预先存在的输出文件。
- Owner恢复后完成整个分析、写出结果并将checkpoint状态标记为COMPLETED。
- 该验证仅针对Linux本机文件系统上的协作进程；不覆盖NFS/SMB或多主机共享文件系统。


## 路径别名竞争治理（56.226）
- _canonical_checkpoint_path 是锁路径与checkpoint I/O路径的单一归一化入口；CLI在建立lock context前规范化参数，防止获得锁后仍经由别名读写另一目标。
- lock metadata schema保持v1，checkpoint内容schema保持v2；本轮不增加持久化字段，也不执行checkpoint迁移。
- 自动化测试覆盖相对/绝对/..路径、最终文件符号链接、父目录符号链接；异常退出后可重新获得锁。
- 端到端双CLI测试由owner通过符号链接checkpoint路径、competitor通过真实目标路径启动。期望同一规范sidecar使competitor失败，且既有checkpoint和失败方输出不变。
- 路径规范化只针对本机可解析路径名；硬链接、bind mount、NFS/SMB、多主机共享路径及运行过程中外部篡改目录拓扑不在承诺范围。

## CI验证记录（56.226）
- FRACAS/Taxonomy Run [48510962460](https://github.com/rexyll/RobotServoSystem/actions/runs/48510962460) success：checkpoint路径专项23/23通过；整体18个测试模块151/151、21/21 CLI smoke test、49/49步骤通过。
- Servo safety timing and arbitration audit Run [48510758593](https://github.com/rexyll/RobotServoSystem/actions/runs/48510758593) success；test与collector-integration-smoke通过。
- 首轮测试发现的两项失败是别名路径访问文件身份的断言错误，已改为os.path.samefile；未发现生产锁路径逻辑失败。

## Sidecar故障与文件系统身份验证（56.227）
- `os.open`权限错误、`flock`非竞争性I/O错误、`fchmod`、元数据`write`或`fsync`失败时必须失败关闭：不进入context yield，因此CLI不会读取/创建/更新checkpoint或写入结果文件。
- 获取阶段身份核验使用`fstat(fd)`与`stat(path, follow_symlinks=False)`比较设备号和inode；sidecar路径必须仍指向同一个普通文件。支持`O_NOFOLLOW`的平台拒绝最终sidecar符号链接。
- 若 sidecar 在获取阶段被unlink并替换为另一inode，身份核验必须拒绝该次获取；描述符关闭后，新的sidecar可再次竞争。
- 已存在sidecar权限在成功获取锁后被`fchmod`收敛为0600。诊断元数据写入失败可能留下空/不完整sidecar内容；其内容不是锁权威状态，后续成功获取会重写。checkpoint数据在这些失败路径上必须保持不变。
- checkpoint原子替换会改变checkpoint inode；sidecar必须保持同一inode，不能随checkpoint替换。外部主体在context yield之后删除/替换sidecar仍可能让其他进程锁定新inode，无法由普通flock完全防止；此类操作违反本协议，当前不宣称具有恶意本地写入者防护能力。

## CI验证记录（56.227）
- FRACAS/Taxonomy Run [48516831456](https://github.com/rexyll/RobotServoSystem/actions/runs/48516831456) success：checkpoint专题30/30、18模块158/158、21/21 CLI smoke test、49/49工作流步骤全部通过。
- Servo safety timing and arbitration audit Run [48516831367](https://github.com/rexyll/RobotServoSystem/actions/runs/48516831367) success；test与collector-integration-smoke两个作业均成功。
- 以上为合成输入和GitHub Linux runner上的本机POSIX软件验证；不能外推至多主机共享文件系统或真实伺服硬件。

## CLI结果输出与异常退出恢复（56.228）
- CLI文件输出采用同目录临时文件+文件fsync+os.replace+目录fsync。替换前失败必须保留原输出文件且清理临时文件；替换后目录fsync失败时新文件已可见，但不宣称其崩溃持久性已确认。
- 已存在普通输出文件替换后保留原权限位；新建结果文件使用0600。输出目标须为普通文件，目录及特殊文件目标拒绝。
- checkpoint在结果输出前已经保存为COMPLETED；若输出失败，锁上下文退出时释放flock，完成checkpoint保留以供重试。使用有效新输出路径可重新执行并从缓存生成结果，resume_count增加。
- Linux进程被SIGKILL终止时，内核关闭进程描述符并释放flock；最后一次原子持久化的checkpoint保持IN_PROGRESS，后续CLI通过同一sidecar取得锁并恢复。测试至少确认一条attempt已持久化后再杀进程。
- SIGKILL测试还将恢复结果的run_id、confidence set components、profile点数和端点质量字段与独立无checkpoint基线比对；elapsed_seconds和缓存复用工作量指标不作等值比较。
- 这只是本机POSIX进程/文件系统验证，不等同于断电/掉电持久性、设备缓存掉电保护、NFS/SMB或多主机锁验证。

## CI验证记录（56.228）
- FRACAS/Taxonomy Run [48522017756](https://github.com/rexyll/RobotServoSystem/actions/runs/48522017756) success：checkpoint/CLI专项36/36、整体18模块164/164、21/21 CLI smoke test、49/49工作流步骤全部通过。
- Servo safety timing and arbitration audit Run [48521901161](https://github.com/rexyll/RobotServoSystem/actions/runs/48521901161) success，test与collector-integration-smoke两个作业均成功。
- 首轮CLI冒烟测试发现newline参数双重转义，已在提交22c719ee2b9008b00219a70a582a281b7e744527修正，修正后全套CI通过。
- SIGKILL仅证明进程退出后本机POSIX内核释放flock；不等同于掉电持久性或多主机锁语义。

## CLI输出路径身份冲突防护（56.229）
- 启用checkpoint且指定--output时，必须在获取sidecar锁之前检查输出目标不得指向checkpoint文件本身，也不得指向对应的`<checkpoint>.lock` sidecar。
- 比较路径时先对checkpoint与输出路径执行`expanduser().resolve(strict=False)`；该比较覆盖相对/绝对、`.`/`..`和可解析符号链接别名。
- 对已存在对象进一步使用`os.path.samefile`比较文件身份，以识别checkpoint或sidecar的硬链接别名。不能只依赖字符串路径或`Path.resolve`。
- 冲突必须失败关闭，不能创建/更新checkpoint，不能打开或截断sidecar，不能生成结果临时文件。拒绝输出覆盖sidecar尤其重要：原子替换lock文件会改变inode，使其他进程可能锁住新inode并绕过原持有者的锁。
- 此校验是CLI参数的前置保护，不是对抗性目录写入者防护；验证之后外部主体仍可能更改目录项、符号链接或硬链接关系。checkpoint路径自身经硬链接别名启动的多进程锁互斥仍未因此获得保证。

## COMPLETED checkpoint与结果发布之间的崩溃窗口（56.229）
- 运行结果先完整保存为`COMPLETED` checkpoint，再执行原子结果文件发布；这两个文件不是同一个跨文件事务。
- 若进程在checkpoint的`COMPLETED`持久化之后、结果文件`os.replace`之前退出，输出文件可能尚不存在或仍是旧版本，但checkpoint缓存应完整保留。
- 重启CLI时，现有checkpoint会被校验并重新进入`IN_PROGRESS`恢复流程、增加`resume_count`；复用已持久化的replicate cache重新构造结果，再次执行原子输出。恢复成功后checkpoint重新标记`COMPLETED`。
- Linux故障测试通过测试进程将`_write_output_atomic`替换为阻塞门，精确停在结果发布调用之前；确认checkpoint已经是`COMPLETED`后SIGKILL owner，再以正式CLI恢复并写出结果。此测试不代表两个文件的原子事务，也不证明掉电持久性。

## 本轮格式与边界
- checkpoint内容格式v2和lock sidecar metadata v1不变，不新增字段、不迁移数据。
- 只防止CLI的结果输出路径与checkpoint/sidecar身份冲突；不把硬链接别名纳入checkpoint多进程锁身份协议。
- 仅在Linux本机POSIX文件系统上执行符号链接/硬链接和SIGKILL端到端验证；不外推到NFS/SMB、多主机、bind mount、不同mount namespace或恶意并发目录项篡改。


## CI验证记录（56.229）
- FRACAS/Taxonomy Run [48531827545](https://github.com/rexyll/RobotServoSystem/actions/runs/48531827545) success：18个测试模块168/168、checkpoint/CLI专项40/40、21/21 CLI smoke test、49/49工作流步骤通过。
- Servo safety timing and arbitration audit Run [48531827600](https://github.com/rexyll/RobotServoSystem/actions/runs/48531827600) success：test与collector-integration-smoke两个作业均通过。
- 仅为synthetic_calculation与GitHub Linux runner本机POSIX软件验证，不代表掉电、NFS/SMB、多主机或真实伺服硬件验证。

## stdout写入失败与完成checkpoint重试（56.229补充）
- 未提供`--output`时，CLI在checkpoint已经保存为`COMPLETED`后通过stdout打印JSON。若stdout写入触发`BrokenPipeError`（属于`OSError`），异常离开checkpoint lock context时必须释放flock；正式checkpoint仍保留`COMPLETED`状态。
- 操作人员可使用相同输入和checkpoint重新运行CLI，并指定有效的`--output`文件路径。恢复加载将校验checkpoint并递增`resume_count`，复用已持久化replicate cache并重新发布结果。
- 测试使用测试专用包装器在stdout打印边界确定性注入`BrokenPipeError`，随后检查锁可重新获取、checkpoint未丢失，并完成文件输出恢复。该注入验证Python异常/锁上下文路径，不替代不同终端、shell管道或远端会话的全面兼容测试。

## CI最终扩展验证记录（56.229）
- FRACAS/Taxonomy Run [48532646861](https://github.com/rexyll/RobotServoSystem/actions/runs/48532646861) success：18模块169/169；checkpoint/CLI专项41/41；21/21 CLI smoke test、49/49步骤通过。
- Servo safety timing and arbitration audit Run [48532647273](https://github.com/rexyll/RobotServoSystem/actions/runs/48532647273) success，test与collector-integration-smoke均成功。
- 41项专项覆盖输出目标冲突、checkpoint/sidecar身份、COMPLETED至结果发布中断恢复和stdout BrokenPipe失败后的锁释放与文件输出重试。


## Checkpoint硬链接别名拒绝（56.230）

- 现有设计使用 `<canonical-checkpoint-path>.lock` 作为每个路径身份的sidecar。两个硬链接路径虽然指向同一inode，却可能派生出不同sidecar，造成同一checkpoint被两个遵守协议的CLI进程并发写入。
- 对已存在的checkpoint，`_ensure_checkpoint_single_link` 使用规范化路径后的 `os.stat(..., follow_symlinks=False)` 检查文件类型和 `st_nlink`；要求目标为普通文件且 `st_nlink == 1`。多硬链接目标fail closed，错误提示明确指出硬链接别名不受支持。
- 检查点：创建/打开sidecar之前；flock成功获取之后；读取checkpoint之前；原子checkpoint替换开始之前。checkpoint不存在时允许首次创建；已有符号链接路径先经 `resolve(strict=False)` 解析到目标，目标只有一个硬链接名时继续允许。
- 这是一项保守约束，不尝试枚举全机文件名或将所有硬链接映射到全局锁。用户应选择单一checkpoint路径，移除额外硬链接后重试。
- 竞态边界：`st_nlink` 是检查时刻的文件系统快照。重复检查缩小了窗口，但不抵御恶意/并发主体在最后一次检查后继续创建硬链接、替换目录项或篡改路径。bind mount、reflink/复制文件、网络文件系统和跨主机锁语义仍不在承诺范围。
- 格式兼容：checkpoint v2和lock metadata v1不变；不迁移checkpoint内容，也不改变单写者锁协议。

### 依据与测试
- Python官方文档将 `os.stat_result.st_nlink` 定义为硬链接数量；Linux `stat(3type)` 对该字段作相同定义。来源登记见SRC-01-1076～1077。
- 自动化测试覆盖：已有硬链接在sidecar创建前拒绝；load与atomic-save直接入口拒绝；锁获取后注入新硬链接时二次检查失败并释放锁；真实CLI拒绝且不修改checkpoint、别名文件和输出文件。

## CI验证记录（56.230）
- FRACAS/Taxonomy Run [48548942908](https://github.com/rexyll/RobotServoSystem/actions/runs/48548942908) success：18模块173/173；checkpoint/CLI专项45/45；21/21 CLI smoke test；49/49 workflow steps。
- 新增硬链接保护4项测试通过；checkpoint v2与lock metadata v1保持不变。
- 本轮未重新运行Servo safety timing audit；以上仅为Bootstrap checkpoint软件路径验证。

## Checkpoint父目录fsync失败与可见提交恢复（56.231）

- 保存顺序：同目录临时文件写入、flush、临时文件fsync、checkpoint identity复核、os.replace、父目录fsync。
- 临时文件fsync失败或os.replace失败发生在路径替换前：旧checkpoint应保持不变，临时文件清理。
- os.replace成功后，checkpoint新内容已经在当前运行的目录命名空间可见；随后父目录fsync若失败，保存函数应报告OSError。此时新checkpoint可见，但目录项崩溃/掉电持久性没有得到确认，不能把失败误报为“旧文件未变”或“新文件已可靠持久化”。
- CLI收到该异常时非零退出并释放flock；结果输出尚未执行。重启使用相同输入和checkpoint，可对仍可见的checkpoint做完整性、run definition、source fingerprint、环境校验，加载cache并递增resume_count，再完成结果发布。
- 56.231测试在子进程中用sitecustomize将EIO仅注入“checkpoint文件已显示COMPLETED”之后的目录fsync，确保故障发生在os.replace之后。测试确认checkpoint可见、结果未发布、锁可重新获得；移除注入后正式CLI恢复并输出，resume_count=1。
- 依据SRC-01-1078 Linux fsync(2)：文件fsync不必然同步父目录项，需另行fsync目录描述符；SRC-01-1079 Python os.fsync说明Unix上调用native fsync。
- 限制：该测试不是断电模拟，也不证明硬件缓存、具体文件系统挂载选项、NFS/SMB/CIFS或多主机卷的持久性/锁语义。

### 56.231 CI验证
- FRACAS/Taxonomy Run [48553098767](https://github.com/rexyll/RobotServoSystem/actions/runs/48553098767) success：18模块174/174、checkpoint/CLI 46/46、21/21 CLI smoke tests、49/49 workflow steps。



## Checkpoint父目录fsync的O_DIRECTORY可选标志回退（56.232）

- Python将`O_DIRECTORY`标为平台扩展常量，不保证所有Python构建所链接的C库均提供该常量；不得使用`hasattr(os, "O_DIRECTORY")`决定是否调用父目录fsync。
- `_fsync_directory(directory_path)`始终尝试打开父目录，标志为`os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)`。平台提供O_DIRECTORY时使用它作为打开阶段的目录类型保护；平台缺少该标志时以O_RDONLY打开。
- 无论是否提供O_DIRECTORY，打开后都必须使用`os.fstat(directory_fd)`并通过`stat.S_ISDIR`确认fd指向目录。若不是目录，抛出`OSError(ENOTDIR)`；不得继续fsync。
- 类型确认成功后无条件调用`os.fsync(directory_fd)`；open/fstat/fsync错误均向上抛出，fd通过finally关闭。目录fsync返回EINVAL/EIO等错误时不静默降级为成功。
- 若`os.replace`已成功而目录fsync失败，新checkpoint在当前命名空间可能可见，但目录项崩溃/掉电持久性未确认；沿用56.231恢复语义。
- 该回退只消除对可选O_DIRECTORY标志的依赖，不证明所有Unix平台或所有文件系统都支持目录fsync。checkpoint持久模式仍依赖POSIX`fcntl.flock`；Windows不因此获得该模式支持。
- 验证：新增无O_DIRECTORY标志回退测试，确认临时文件与父目录均被fsync；新增非目录fd注入，确认ENOTDIR拒绝和描述符关闭。测试运行环境与跨平台验证矩阵记录在56.232专题报告和resources/templates中。
- 来源：SRC-01-1080～1081（Python官方O_DIRECTORY/os.open与os.fstat/stat.S_ISDIR文档）；SRC-01-1078～1079继续支撑目录fsync职责和Python fsync API。尚未在macOS/FreeBSD等平台实测。

- FRACAS/Taxonomy代码验证Run [48554320893](https://github.com/rexyll/RobotServoSystem/actions/runs/48554320893)与文档索引复验Run [48554710240](https://github.com/rexyll/RobotServoSystem/actions/runs/48554710240)均success：18模块176/176、checkpoint48/48、21/21 CLI smoke、49/49 workflow steps。


## macOS目录fsync实测与设备缓存边界（56.233）

- GitHub Actions `macos-26`真实runner实测：macOS 26.7.2、arm64、Python 3.15.2；`fcntl.flock`和`os.O_DIRECTORY`可用。
- 目录fd以`O_RDONLY | O_DIRECTORY`打开后，`os.fstat`/`stat.S_ISDIR`确认类型，macOS runner上的`os.fsync(directory_fd)`返回成功。
- checkpoint专项48项测试45项通过、3项Linux专属SIGSTOP/SIGCONT/SIGKILL测试跳过；56.231目录fsync EIO恢复、56.232无O_DIRECTORY模拟回退和非目录fd拒绝测试均通过。
- 同一Run中的Linux全量FRACAS/Taxonomy job 18模块176/176、checkpoint48/48、21/21 CLI smoke、49/49步骤通过；Run [48555741897](https://github.com/rexyll/RobotServoSystem/actions/runs/48555741897) overall success。
- macOS普通`fsync`成功不应扩大解释为掉电/驱动器缓存持久性。macOS fsync手册提醒设备可能继续缓存或重排写入；当前实现仍调用普通`os.fsync`，未实现/验证`F_FULLFSYNC`。来源SRC-01-1082。
- 本测试只代表一个GitHub-hosted macOS 26.7.2 arm64 runner，未采集临时目录具体文件系统类型；不代表APFS外其他文件系统、FreeBSD、其他Unix或用户目标硬件已验证。


## Checkpoint的macOS F_FULLFSYNC持久性等级（56.234）

### 模式与同步顺序

CLI新增`--checkpoint-durability`：
- `os-fsync`：默认。临时文件与replace后的父目录分别调用`os.fsync`。
- `macos-fullfsync`：仅Darwin且运行时`fcntl.F_FULLFSYNC`可用时开放。临时文件与replace后的父目录分别调用`fcntl.fcntl(fd, fcntl.F_FULLFSYNC)`。

保存顺序仍为临时文件写入/flush、临时文件同步、checkpoint身份复核、`os.replace`、父目录同步。强刷新模式中F_FULLFSYNC包含fsync语义并请求驱动缓存刷新；平台、常量缺失或系统调用失败时显式报错，不自动降级。

### Metadata与兼容性

- checkpoint v2增加可选`durability_policy`对象：`policy_version`、`requested_mode`、`platform`、`file_sync_api`、`parent_directory_sync_api`。
- 该对象在`integrity_sha256`生成前写入，篡改会使完整性校验失败。
- 该属性不是required；不包含它的历史checkpoint v2仍可读取和恢复。下一次保存自动添加策略字段；format_version仍为2。
- 该字段记录所请求API与平台，不表示系统调用一定成功，更不证明设备缓存或物理介质状态。replace后父目录同步失败仍按56.231处理。
- 持久性模式不属于热模型计算定义；恢复后可切换模式，随后的checkpoint保存将记录新请求。

### Scope与性能

- 默认保留普通`os.fsync`，避免每次checkpoint保存无条件承担设备队列flush的潜在时延。
- 强刷新选项只覆盖checkpoint临时文件与其父目录；lock sidecar诊断元数据及最终CLI输出文件仍走既有普通`os.fsync`路径。结果输出可以从checkpoint重新生成。
- macOS 26.7手册称F_FULLFSYNC当前实现于HFS、MS-DOS(FAT)、UDF和APFS，操作可能耗时较长，某些设备可能忽略请求；本项目未对runner底层卷类型、真实SSD/桥接器/RAID/虚拟磁盘或断电行为作验证。
- F_BARRIERFSYNC是顺序barrier而非持久性等级替代，不纳入本实现。
- macOS 26.7.2 arm64 / Python3.15.2 GitHub runner已验证普通文件fd、目录fd及replace后父目录fd的F_FULLFSYNC调用成功；另通过CLI完整执行强刷新checkpoint并核验metadata。CI Run [48558731218](https://github.com/rexyll/RobotServoSystem/actions/runs/48558731218) success。
