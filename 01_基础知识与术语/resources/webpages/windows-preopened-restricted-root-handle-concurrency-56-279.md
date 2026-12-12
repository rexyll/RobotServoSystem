# Pre-opened restricted RootDirectory handle vs still-open DELETE staging handle（56.279）

## 目的

区分Windows Server 2022上`STATUS_SHARING_VIOLATION`是RootDirectory HANDLE本身请求DELETE、还是同一目录对象仍有另一个DELETE-capable staging HANDLE保持打开导致。前一轮2×2矩阵已表明：当目标目录HANDLE在没有其它staging DELETE handle干扰时使用，Server2022含DELETE DesiredAccess失败、不含DELETE成功；这次固定RootDirectory为不含DELETE的预打开HANDLE，只改变目录rename handle是否仍保持打开。

## 句柄与操作条件

- OS/FS：Windows Server 2022 build20348 / NTFS；Windows Server 2025 build26100 / NTFS。
- staging rename HANDLE：DesiredAccess `0x001100A1` = LIST_DIRECTORY | TRAVERSE | READ_ATTRIBUTES | SYNCHRONIZE | DELETE；ShareMode `0x7` = READ | WRITE | DELETE。
- pre-opened RootDirectory HANDLE：DesiredAccess `0x001000A1` = LIST_DIRECTORY | TRAVERSE | READ_ATTRIBUTES | SYNCHRONIZE（不含DELETE）；ShareMode同为`0x7`。
- reopened RootDirectory HANDLE：按已发布的新路径重新打开，DesiredAccess/ShareMode/open flags与pre-opened RootDirectory完全相同。
- 两个HANDLE在目录rename前即已打开，并在rename前后读取File ID；确认它们指向同一目录对象。RootDirectory和staging HANDLE均使用`BACKUP_SEMANTICS | OPEN_REPARSE_POINT`。
- 目录本身由DELETE-capable staging HANDLE通过Native class10先重命名到`published-restricted-root`。之后执行三个nested-file rename：staging HANDLE仍打开时用pre-opened restricted handle；关闭staging HANDLE后继续用同一个pre-opened restricted handle；关闭staging HANDLE后再按路径reopen并使用新handle。

## 结果

| OS | RootDirectory handle | staging DELETE handle | Native class10 | target / File ID |
|---|---|---|---|---|
| Server 2022 build20348 | 预先打开，不含DELETE | 仍打开 | `0xC0000043 STATUS_SHARING_VIOLATION` | target不存在 |
| Server 2022 build20348 | 同一个旧HANDLE，不含DELETE | 已关闭 | `STATUS_SUCCESS` | target出现，File ID匹配source |
| Server 2022 build20348 | 按published路径reopen，不含DELETE | 已关闭 | `STATUS_SUCCESS` | target出现，File ID匹配source |
| Server 2025 build26100 | 预先打开，不含DELETE | 仍打开 | `STATUS_SUCCESS` | target出现，File ID匹配source |
| Server 2025 build26100 | 同一个旧HANDLE，不含DELETE | 已关闭 | `STATUS_SUCCESS` | target出现，File ID匹配source |
| Server 2025 build26100 | 按published路径reopen，不含DELETE | 已关闭 | `STATUS_SUCCESS` | target出现，File ID匹配source |

Server 2022关键顺序：目录rename成功；预打开RootDirectory HANDLE与staging rename HANDLE的File ID在rename前和后均匹配；在staging HANDLE仍打开时nested rename返回`0xC0000043`；关闭staging HANDLE后，不重新打开RootDirectory，直接用同一pre-opened handle执行下一份source file的rename即`STATUS_SUCCESS`；按路径reopen后也success。三个nested source File ID均稳定，成功的两个target File ID均与source匹配，cleanup成功。

Server 2025同样三个nested阶段均成功；即使DELETE-capable staging HANDLE仍打开，预打开的restricted RootDirectory也能工作。

## IO_STATUS_BLOCK状态解释

对Server 2022的`STATUS_SHARING_VIOLATION`，系统调用返回值是`0xC0000043`；探针的IO_STATUS_BLOCK是在调用前零初始化，调用后原始Status字段仍为0。该字段不能据此解读为成功完成。Microsoft `IO_STATUS_BLOCK`文档说明：若I/O例程返回状态不是`STATUS_PENDING`，调用者应以例程返回状态为准，而不是依赖IO_STATUS_BLOCK中的Status。探针已更新为对负值立即返回NTSTATUS将`IO_STATUS_VALID=0`，只保留IOSB字段为raw诊断值；成功的同步调用则`IO_STATUS_VALID=1`。来源SRC-01-1158。

## 解释与修正

这项结果说明Server 2022的sharing violation不只与RootDirectory HANDLE自身DesiredAccess有关。对于同一目录对象：

1. RootDirectory HANDLE不含DELETE，但另一个仍打开的staging HANDLE持有DELETE DesiredAccess时，nested rename仍会发生`STATUS_SHARING_VIOLATION`。
2. 关闭这个DELETE-capable staging HANDLE后，同一个已经预打开、不含DELETE的RootDirectory HANDLE无需重开即可成功。这直接证明，在该Server2022 hosted runner上，目录对象的namespace rename并没有使预打开restricted handle失效；失败与并发保留的staging HANDLE状态相关。
3. 重新打开restricted RootDirectory也成功，但本实验表明在关闭staging HANDLE后，reopen并不是修复所必需的变量。
4. Server2025 build26100在staging HANDLE仍打开时也成功，说明行为具有Windows build差异。

结合此前2×2 matrix，目前Server2022 / NTFS runner至少有两个已测得的sharing-violation触发条件：RootDirectory HANDLE自身DesiredAccess含DELETE；或者同一目录对象上另一个DELETE-capable staging HANDLE仍保持打开。`FILE_SHARE_DELETE`单独开关在此前2×2 fresh/reopened profile中没有独立影响；当前并发测试两个句柄均使用share `0x7`。

这比此前“只有RootDirectory HANDLE自身DELETE access导致失败”更完整，也修正了“自身rename后的旧handle不可复用”的简化解释。第三方Windows 10报告可能测到相似的handle生命周期表象，但本仓库现在有Server2022上的可重复变量隔离证据：关闭DELETE staging HANDLE后，原有受限句柄即可继续使用，因而reopen本身不是唯一有效动作。

该结果只在Windows Server 2022 build20348和Server2025 build26100的hosted NTFS runner上成立。尚未采集内核调用栈或minifilter轨迹，不能确定由NTFS、Filter Manager、具体filter还是其它I/O manager路径实施拒绝，也不能外推到本地Windows 10/Server2022、ReFS、SMB或不同驱动环境。

## 生产语义影响（尚未改代码）

对于目录staging发布，Server2022 hosted runner证据支持在目录rename完成后释放持有DELETE DesiredAccess的staging HANDLE，再用不含DELETE DesiredAccess的RootDirectory HANDLE进行下一级relative rename。测试显示，在关闭staging HANDLE后，预先打开的restricted HANDLE和重新打开的restricted HANDLE均可工作；实际生产策略仍需结合失败回滚、cleanup、目录身份验证和并发访问契约审查。本轮没有修改生产writer，也没有采纳统一reopen方案。

## CI / 数据

- Probe commit: `fe13ff9c0100a796bebc233c10d033371001c2c1`
- IOSB validity logging correction: `7986c9a74240b464e5f901e9521bb998dc23a7da`
- Server 2025 job (build26100): https://github.com/rexyll/RobotServoSystem/actions/runs/48986944295/job/150672486467
- Server 2022 job (build20348): https://github.com/rexyll/RobotServoSystem/actions/runs/48986944295/job/150672486720
- Updated IOSB logging run: https://github.com/rexyll/RobotServoSystem/actions/runs/48987292550
- Prototype run `48986944295`: Windows Server 2022, Windows Server 2025, Ubuntu, macOS all success.
- Whole validation run `48986944289`: validate, Windows dir_fd capability, macOS durability all success.
- Dataset: `resources/datasets/win32-preopened-restricted-root-handle-concurrency-56-279.csv`.
- Hosted runner evidence only; no local WinDbg trace.