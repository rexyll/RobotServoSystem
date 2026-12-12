# RootDirectory directory-HANDLE DELETE DesiredAccess × FILE_SHARE_DELETE 2×2（56.279）

## 目的

将此前Windows Server 2022上“old self-renamed HANDLE失败、reopened HANDLE也失败”的观察进一步拆分。旧矩阵把directory HANDLE的DELETE DesiredAccess与FILE_SHARE_DELETE同时改变，不能归因。新增四格：DesiredAccess是否包含DELETE × ShareMode是否包含FILE_SHARE_DELETE。注意：本2×2对每个cell重新打开RootDirectory handle时，上一阶段持有DELETE access的staging handle已经关闭，因此此矩阵隔离的是当前RootDirectory handle自身的DesiredAccess/ShareMode，不测试另一个DELETE-capable handle并发保持打开的情况。

## 固定条件

- 文件系统：NTFS；Server 2022 build20348与Server 2025 build26100。
- Directory handle base DesiredAccess：`FILE_LIST_DIRECTORY | FILE_TRAVERSE | FILE_READ_ATTRIBUTES | SYNCHRONIZE` = `0x001000A1`；factor A按需额外OR `DELETE`（`0x00010000`）。
- Base ShareMode：`FILE_SHARE_READ | FILE_SHARE_WRITE`=`0x3`；factor B按需额外OR `FILE_SHARE_DELETE`（`0x4`）。
- Open flags：`FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT`=`0x02200000`。
- Source file HANDLE share固定READ|WRITE；rename调用固定Native `FileRenameInformation` class 10；每个cell独立source/target文件和清理。

## 2×2结果

| OS | DELETE access | FILE_SHARE_DELETE | Native NTSTATUS | target / ID |
|---|---:|---:|---|---|
| Server 2022 build20348 | 否 | 否 | `STATUS_SUCCESS` | target出现，File ID匹配 |
| Server 2022 build20348 | 是 | 否 | `0xC0000043 STATUS_SHARING_VIOLATION` | target不存在，源ID稳定 |
| Server 2022 build20348 | 否 | 是 | `STATUS_SUCCESS` | target出现，File ID匹配 |
| Server 2022 build20348 | 是 | 是 | `0xC0000043 STATUS_SHARING_VIOLATION` | target不存在，源ID稳定 |
| Server 2025 build26100 | 否 | 否 | `STATUS_SUCCESS` | target出现，File ID匹配 |
| Server 2025 build26100 | 是 | 否 | `STATUS_SUCCESS` | target出现，File ID匹配 |
| Server 2025 build26100 | 否 | 是 | `STATUS_SUCCESS` | target出现，File ID匹配 |
| Server 2025 build26100 | 是 | 是 | `STATUS_SUCCESS` | target出现，File ID匹配 |

WDK minimum additional cell `DesiredAccess=FILE_TRAVERSE|FILE_READ_ATTRIBUTES=0xA0`, share READ|WRITE，也在两种Server版本成功。

## 结论

在本次GitHub-hosted Windows Server 2022 build20348 / NTFS环境中，当前RootDirectory handle是否请求`DELETE` DesiredAccess与失败严格相关；是否授予`FILE_SHARE_DELETE`没有独立影响。该矩阵的测试前提是同一目录对象上已没有另一个DELETE-capable staging handle并发保持打开。Server 2025 build26100 / NTFS四格均成功。

因此，Server 2022先前old-handle/reopen两个case都返回`STATUS_SHARING_VIOLATION`，不能归因于“自身重命名过的HANDLE不可复用”：两种句柄当时都带DELETE DesiredAccess，而本次freshly reopened root profile也只在含DELETE access的两格失败。更准确的结论是该Server2022 runner对含DELETE access的RootDirectory handle产生sharing violation；Server2025没有此观察。

后续并发句柄实验（SRC-01-1157）发现：即使当前RootDirectory handle不含DELETE，同一目录对象另有一个DELETE-capable staging handle保持打开时，Server2022也会返回STATUS_SHARING_VIOLATION；关闭那个staging handle后，同一旧restricted RootDirectory handle立即成功。因此本2×2不能单独解释所有Server2022失败，必须和并发staging-handle状态合并解读。详细三阶段对照见`resources/datasets/win32-preopened-restricted-root-handle-concurrency-56-279.csv`及`resources/webpages/windows-preopened-restricted-root-handle-concurrency-56-279.md`。该现象可能与Windows版本/内核文件系统栈实现差异有关，但当前尚未采集对象管理器/NTFS/Filter Manager调用栈，不能确定由哪一层拒绝。不能外推到用户本地Server2022、Windows10、ReFS、SMB或安装不同minifilter的环境。

## CI

- Probe commit: `d84f20d70c1191d5f1d595b34b0e38bbd564b692`
- Windows Server 2025 job: https://github.com/rexyll/RobotServoSystem/actions/runs/48984833709/job/150665789190
- Windows Server 2022 job: https://github.com/rexyll/RobotServoSystem/actions/runs/48984833709/job/150665789434
- Whole prototype run: https://github.com/rexyll/RobotServoSystem/actions/runs/48984833709 (Windows / macOS / Ubuntu all success)
- Overall validation: https://github.com/rexyll/RobotServoSystem/actions/runs/48984833683 (all jobs success)