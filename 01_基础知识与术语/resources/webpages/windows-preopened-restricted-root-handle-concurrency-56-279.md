# Pre-opened restricted RootDirectory handle vs still-open DELETE staging handle（56.279）

## 目的

进一步区分Windows Server 2022上`STATUS_SHARING_VIOLATION`是由RootDirectory HANDLE本身请求DELETE、还是同一目录对象仍有另一个DELETE-capable staging HANDLE保持打开导致。前一轮2×2矩阵已表明：当目标目录HANDLE在没有其他staging DELETE handle干扰的情况下使用时，Server 2022含DELETE DesiredAccess失败、不含DELETE成功；这次固定RootDirectory为不含DELETE的预打开HANDLE，只改变目录rename handle是否仍保持打开。

## 句柄与操作条件

- OS/FS：Windows Server 2022 build20348 / NTFS；Windows Server 2025 build26100 / NTFS。
- staging rename HANDLE：DesiredAccess `0x001100A1` = LIST_DIRECTORY | TRAVERSE | READ_ATTRIBUTES | SYNCHRONIZE | DELETE；ShareMode `0x7` = READ | WRITE | DELETE。
- pre-opened RootDirectory HANDLE：DesiredAccess `0x001000A1` = LIST_DIRECTORY | TRAVERSE | READ_ATTRIBUTES | SYNCHRONIZE（不含DELETE）；ShareMode同为`0x7`。
- reopened RootDirectory HANDLE：按已发布的新路径重新打开，DesiredAccess/ShareMode/open flags与pre-opened RootDirectory完全相同。
- 两个HANDLE在目录rename前即已打开，并在rename前后读取File ID；确认它们指向同一目录对象。RootDirectory和staging handle均使用`BACKUP_SEMANTICS | OPEN_REPARSE_POINT`。
- 目录本身由DELETE-capable staging HANDLE通过Native class10先重命名到`published-restricted-root`。之后执行三个nested-file rename：stage handle仍打开时用pre-opened restricted handle；关闭stage handle后继续用同一个pre-opened restricted handle；关闭stage handle后再按路径reopen并使用新handle。

## 结果

| OS | pre-opened restricted root | staging DELETE handle状态 | Native class10 | target / File ID |
|---|---|---|---|---|
| Server 2022 build20348 | 已预打开，不含DELETE | 仍打开 | `0xC0000043 STATUS_SHARING_VIOLATION` | target不存在 |
| Server 2022 build20348 | 同一个旧HANDLE，不含DELETE | 已关闭 | `STATUS_SUCCESS` | target出现，File ID匹配source |
| Server 2022 build20348 | 按published路径reopen，不含DELETE | 已关闭 | `STATUS_SUCCESS` | target出现，File ID匹配source |
| Server 2025 build26100 | 已预打开，不含DELETE | 仍打开 | `STATUS_SUCCESS` | target出现，File ID匹配source |
| Server 2025 build26100 | 同一个旧HANDLE，不含DELETE | 已关闭 | `STATUS_SUCCESS` | target出现，File ID匹配source |
| Server 2025 build26100 | 按published路径reopen，不含DELETE | 已关闭 | `STATUS_SUCCESS` | target出现，File ID匹配source |

Server 2022关键顺序：目录rename成功；预打开RootDirectory HANDLE与staging rename HANDLE的File ID在rename前和后均匹配；在staging HANDLE仍打开时nested rename返回`0xC0000043`；关闭staging HANDLE后，不重新打开RootDirectory，直接用同一pre-opened handle执行下一份source file的rename即`STATUS_SUCCESS`；按路径reopen后也success。三个nested source File ID均稳定，成功的两个target File ID均与source匹配，cleanup成功。

Server 2025同样六个阶段均成功；即使DELETE-capable staging HANDLE仍打开，预打开的restricted RootDirectory也能工作。

## 解释与修正

这项结果说明Server 2022的共享冲突不只与RootDirectory HANDLE自身DesiredAccess有关。对于同一目录对象：

1. RootDirectory HANDLE不含DELETE，但另一个仍打开的staging HANDLE持有DELETE DesiredAccess时，nested rename仍会发生`STATUS_SHARING_VIOLATION`。
2. 关闭这个DELETE-capable staging HANDLE后，同一个已经预打开、不含DELETE的RootDirectory HANDLE无需重开即可成功。这直接证明，在该Server2022 hosted runner上，目录对象自己的namespace rename并没有使预打开restricted handle失效；失败与并发保留的staging HANDLE状态相关。
3. 重新打开restricted RootDirectory也成功，但本实验表明在关闭staging HANDLE后，reopen并不是修复所必需的变量。
4. Server2025 build26100在staging HANDLE仍打开时也成功，说明行为具有Windows build差异。

因此，之前的2×2结果仍然成立但范围更窄：RootDirectory HANDLE自身含DELETE时，在Server2022 hosted runner的独立fresh/reopened profile中失败；而本实验新增另一个因素——同一目录对象上另一个DELETE-capable HANDLE仍打开也会使不含DELETE的RootDirectory handle失败。不能把Server2022情况简化为单一的root-handle DesiredAccess因素，也不能把它简单归结为self-renamed handle不可复用。

这提示保留式目录发布逻辑在Windows Server 2022上应单独考虑：完成目录rename后释放DELETE-capable staging HANDLE，再把不含DELETE权限的directory handle用于后续RootDirectory相对操作。当前仅为实验推论，尚未审查或修改生产writer。需要在具体用户Windows环境、过滤驱动组合及目标文件系统上进一步验证。

## CI / 数据

- Probe commit: `dec8a573aefc56e6501cb225f5bcf9ec2dfb6a18`
- Follow-up isolation commit: `fe13ff9c0100a796bebc233c10d033371001c2c1`
- Server 2025 job: https://github.com/rexyll/RobotServoSystem/actions/runs/48986944295/job/150672486467
- Server 2022 job: https://github.com/rexyll/RobotServoSystem/actions/runs/48986944295/job/150672486720
- Prototype run `48986944295`: Windows Server 2022, Windows Server 2025, Ubuntu, macOS all success.
- Overall validation run `48986944289`: validate, Windows dir_fd capability, macOS durability all success.
- Dataset: `resources/datasets/win32-preopened-restricted-root-handle-concurrency-56-279.csv`.
- This remains GitHub-hosted runner evidence, not a local Windows trace or full compatibility guarantee.