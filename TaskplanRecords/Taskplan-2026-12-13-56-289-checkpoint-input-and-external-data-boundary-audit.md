# 56.289 — checkpoint 输入文件与外部数据边界审查

**状态：** COMPLETED（CLI 输入、运行定义摘要、数值依赖与文件访问路径审查）；本轮未修改生产代码、测试或 Schema。

## 审查范围

本轮检查一个具体风险：checkpoint 恢复时，当前运行定义摘要与 checkpoint 中记录的摘要一致，但实际参与计算的数据是否可能已经变化。

审查对象为 servo_motor_thermal_profile_precision CLI 及其热模型 bootstrap、验证、联合推断、模型与 LPTN 依赖。审查基线：main，提交 33873b699eeadb3da063c169d37320531af760b5。

## 代码事实

### 1. 输入 JSON 的读取与身份

- CLI 只在启动时通过 args.input_json.read_text(encoding="utf-8") 读取输入文件一次，再用 json.loads 解析成内存中的 case 对象。
- _checkpoint_run_fingerprint(case) 对整个 case 做深拷贝，仅移除顶层 bootstrap_replicate_schedule，随后通过排序键、紧凑 JSON 编码及 SHA-256 计算摘要。
- 因此 case 内的标定 runs、观测值、模型/参数配置、协方差、随机种子、优化器和搜索设置等 JSON 字段，只要包含在该 case 对象中，都会参与运行定义摘要；并非只对少量选定字段做 fingerprint。
- 输入文件路径和原始 JSON 字节不直接进入摘要。仅改变空白、缩进或对象键顺序而不改变解析后的 JSON 值，不改变摘要；这是有意的语义身份，而不是文件字节身份。
- 输入文件在启动读取之后即被解析为内存对象。后续计算和恢复校验使用该对象，不会在每个 replicate 或 profile 点重新读取原始输入文件。

### 2. 是否存在路径引用或外部数据二次加载

- 对 precision 主脚本及其五个列入 source fingerprint 的 Python 依赖，检查文件读取、open()、环境变量、网络客户端、子进程和动态导入相关路径。
- 除 CLI 入口读取输入 JSON、checkpoint 读写、source fingerprint 对 Python 文件执行 read_bytes() 外，数值计算模块没有发现按 case 字段再次打开数据文件的实现。
- 模型/观测/校准数据由嵌套 JSON 对象直接传入计算函数；未发现诸如 data_file、calibration_file、model_path 等被运行时解析并加载的外部输入路径。
- 热模型/LPTN 中的 source_ref 属于结果保留的来源标注字段；审查到的计算路径没有把该字段当作文件路径打开或读取。
- 因此，在当前这条 precision CLI 计算路径中，没有证据表明存在“JSON case 未变、但引用文件内容变化并悄悄改变计算输入”的路径型缺口。

### 3. 源码依赖覆盖

_checkpoint_source_fingerprint() 对以下六个 Python 文件的原始字节分别计算 SHA-256，再对文件名与摘要的映射计算 canonical SHA-256：

1. servo_motor_thermal_profile_bootstrap_precision.py
2. servo_motor_thermal_profile_bootstrap_validation.py
3. servo_motor_thermal_profile_bootstrap.py
4. servo_motor_thermal_joint_inference.py
5. servo_motor_thermal_model.py
6. servo_motor_lptn.py

- 当前主脚本及上述依赖使用标准库模块；审查到的依赖链没有额外导入仓库内未列入 fingerprint 的 Python 计算模块，也未发现动态导入、插件发现或运行时下载代码。
- 六文件摘要能检测这些文件内容变化，但不是整个仓库、测试代码、输入样例、Python 标准库、解释器二进制或系统数学库的完整制品指纹。
- 如果未来计算路径引入新的本地模块、C/C++ 扩展、插件或运行时加载脚本，必须同步更新依赖清单和恢复兼容策略；否则可能出现计算代码变化未被当前 source fingerprint 检出的情况。

### 4. 环境变量、工作目录与外部服务

- 在上述计算脚本中未发现通过 os.environ / os.getenv 读取环境变量来改变模型参数、优化器、随机流或数值计算的路径。
- 代码未发现网络请求、外部服务查询或子进程输出被用于构造 bootstrap 计算输入。
- 输入 JSON、checkpoint 和输出路径通过 CLI 参数提供；输入路径相对路径的解析受启动时当前工作目录影响，但文件内容一经读取后，路径本身不参与数值计算。
- checkpoint 路径、输出路径、checkpoint 写入间隔和 durability policy 会影响持久化/发布行为及结果诊断元数据，不构成模型观测数据或数值算法输入。checkpoint schedule 的前缀规则另由 checkpoint 恢复校验负责。
- _checkpoint_environment() 仅记录 Python implementation、Python 版本和 random.Random.VERSION。OS、CPU 架构、数学库、硬件浮点行为等仍不在该环境摘要内；这是环境可复现性边界，而不是发现了外部输入文件缺口。

### 5. schedule 排除规则

- 顶层 bootstrap_replicate_schedule 被排除在 run-definition fingerprint 之外，以允许扩展 schedule 后缀。
- 恢复逻辑另行检查旧 schedule 是否为当前 schedule 的合法前缀，并校验 seeds、checkpoint 状态及缓存条目；因此 schedule 不是被完全忽略。
- precision 内部对每个 replicate-count/seed 组合构造候选 case，并将相应 replicate 数与 seed 写入 bootstrap 子 case；这些值由当前 schedule/seeds 驱动，并通过 checkpoint 的独立字段及缓存身份约束。
- 不能把“schedule 不进入摘要”误解为“恢复时可任意更改计算定义”；允许的变化限于实现明确支持的 schedule 前缀扩展。

## 风险判断

| 风险场景 | 当前审查判断 | 说明 |
|---|---|---|
| 输入 JSON 的模型/观测/校准数值被改变 | 已覆盖 | 解析后 case 的相应字段进入 run-definition fingerprint |
| 输入 JSON 只改变空白或键顺序 | 不构成计算输入变化 | 摘要基于 canonical JSON 语义，不是原始文件字节 |
| case 内路径指向的外部文件内容变化 | 当前路径未发现 | 当前数值计算路径没有按 case 路径字段二次加载外部文件 |
| 来源标注 source_ref 所指资源变化 | 不影响当前计算 | 当前代码保留标注，不解析或读取该资源 |
| 新增未纳入 fingerprint 的本地模块/扩展 | 未来需防范 | 当前六文件清单不是自动 import-closure fingerprint |
| Python/OS/CPU/数学库变化 | 仍有边界 | Python implementation/version 有检查，但其余运行时环境未被完整锁定 |
| checkpoint/输出路径、写入间隔变化 | 属于持久化与诊断差异 | 不改变模型 case 的数值输入；路径和运行元数据可能改变输出 JSON |

## 结论

在当前 bootstrap_profile_precision CLI 与已审查依赖链内，没有发现通过 case 文件路径、环境变量、当前工作目录或外部服务，在 fingerprint 之外隐式引入并改变数值计算输入的实际路径。

当前 run-definition fingerprint 覆盖解析后的完整 case（schedule 除外）；source fingerprint 覆盖明确列出的六个计算 Python 文件。因而“case JSON 语义内容相同、列入清单的源码相同，但某个被 case 引用的外部数据文件悄悄变化”的风险，在当前代码路径中没有证据支持。

这不等于完整可复现保证：未纳入摘要的 Python/OS/CPU/数学库环境、未来新增而未登记的代码依赖，以及输入文件在读取前被替换等运行环境问题仍需分别管理。输入文件读取与 fingerprint 之间也不是对文件系统的原子快照；本轮未发现需要改变当前实现的具体缺陷证据。

## 建议与未实施事项

1. **保持 case 自包含原则。** 新增模型输入时，优先把数据作为明确、可校验的 JSON 字段纳入 case；若确需外部文件，必须定义文件身份策略（规范化路径、内容摘要、大小/格式约束）并在恢复前重新验证。
2. **将来源标注与计算输入分开。** source_ref 等字段可用于溯源，但若将来计算代码开始读取其指向的资源，该资源必须成为显式输入并参与 run fingerprint。
3. **维护 source dependency manifest。** 每当新增本地模块、插件、扩展或运行时脚本，更新 fingerprint 清单和恢复兼容测试；可考虑未来用显式依赖清单替代手工散列列表，但本轮不引入新机制。
4. **不要把 Python 环境摘要描述为完整环境锁定。** 如需跨平台可重复性，应另行固定解释器构建、平台/架构、依赖和数学运行时，并通过支持矩阵验证。
5. **不在本轮增加文件摘要、外部资源 manifest、输入快照、环境变量白名单或 schema 字段。** 当前审查没有发现实际外部数据加载缺口；贸然扩展会增加兼容性与迁移成本。

## 验证与影响边界

- 回读 precision CLI 的输入读取、run fingerprint、source fingerprint、环境摘要和 checkpoint 恢复校验。
- 检查 bootstrap、validation、joint inference、thermal model、LPTN 五个依赖文件的导入与文件/环境/网络访问路径。
- 确认本轮仅新增审查记录；未修改生产代码、测试、Schema 或 CI。
- 未执行本地测试，也未触发 CI；不据此声称测试或 CI 通过。
