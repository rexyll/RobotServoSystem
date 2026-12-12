# 自身重命名后的目录 HANDLE 作为 RootDirectory 生命周期对照（56.279）

## 目的

验证一个独立Windows项目报告的第二层目录句柄生命周期问题：被自身rename过的staging-directory HANDLE在继续作为后续文件rename的RootDirectory时返回`STATUS_SHARING_VIOLATION`，而关闭后按目标路径重新打开则成功。此项与Win32 `SetFileInformationByHandle`非空RootDirectory返回87是两个不同的观察问题。

## 严格匹配的目录HANDLE profile

根据PIHC-Team/ParaDev `_open_directory` 与 `_create_file_handle`实现，本轮使用以下与其一致的profile：

| 参数 | staging / retained child handle | parent target handle |
|---|---:|---:|
| DesiredAccess | `FILE_LIST_DIRECTORY | FILE_TRAVERSE | FILE_READ_ATTRIBUTES | SYNCHRONIZE | DELETE` = `0x001100A1` | 不含DELETE = `0x001000A1` |
| ShareMode | `FILE_SHARE_READ | FILE_SHARE_WRITE` = `0x3` | `0x3` |
| Flags | `FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT` = `0x02200000` | 同左 |

源文件HANDLE同样使用share READ|WRITE（无DELETE share）；访问掩码包含GENERIC_READ、GENERIC_WRITE、DELETE与READ_CONTROL。旧staging目录先通过Native class 10重命名到published-child；同一HANDLE随后用于nested file rename。然后关闭它，再以相同DesiredAccess/ShareMode/Flags按published-child路径重开，并执行第二个nested file rename。

## 缓冲区布局匹配

独立项目的ctypes buffer按`sizeof(FILE_RENAME_INFO) + len(encoded)`分配。此探针也按该公式分配：x64 `sizeof(FILE_RENAME_INFO)=24`、FileName offset=20，UTF-16文件名实际字节长度放入FileNameLength；整个buffer零初始化，尾端有4个0 padding bytes，不向FileNameLength追加NUL。三个调用分别是：

| 调用 | FileNameLength | Struct size | Buffer size |
|---|---:|---:|---:|
| staged directory -> published-child | 30 | 24 | 54 |
| old self-renamed root HANDLE -> nested file | 52 | 24 | 76 |
| reopened root HANDLE -> nested file | 62 | 24 | 86 |

## 结果

| 调用 | Native class | RETURN_NTSTATUS | IO_STATUS_BLOCK.Status | 结果 |
|---|---:|---|---|---|
| staged directory own rename | 10 | `0x00000000` | `0x00000000` | 成功，目录HANDLE最终路径变为published-child；Directory File ID前后稳定 |
| reuse same HANDLE after own rename | 10 | `0x00000000` | `0x00000000` | 成功；nested target出现且File ID匹配源文件 |
| close old handle, reopen by path, then rename | 10 | `0x00000000` | `0x00000000` | 成功；nested target出现且File ID匹配源文件 |

所有Native调用均同步完成、IO_INFORMATION=0、RtlNtStatusToDosError=0。源文件/目录身份观察匹配，清理成功，probe root cleanup成功。

## 解释边界

1. 在GitHub-hosted Windows Server 2025 build 26100 / NTFS上，本轮未复现第三方Windows 10 Pro for Workstations build19045 / NTFS报告的旧目录HANDLE重用失败。严格匹配该报告公开源码中的DesiredAccess、ShareMode、open flags和ctypes结构缓冲区长度后，旧HANDLE与重新打开的HANDLE两种方式都成功。
2. 这不能否定Windows 10 build19045或其它Windows版本/驱动过滤环境的独立报告；当前测试环境不同，版本和host filter差异仍未隔离。
3. 对方的issue/PR是独立社区测量，且PR #2截至2026-12-12仍未合并；其提案不是Microsoft正式修复建议，不应直接移植。
4. 本轮仅作生命周期对照，不改变生产writer，不添加reopen policy，也不使用Native接口替代Win32生产路径。

## 复现来源

- Project probe commit (exact directory HANDLE access profile): `f47d559f9e6a8a1cc04b5270087078e47284ff48`
- Buffer-layout-matched probe commit: `7d6cb9add15388afefe8440dfb3d4d34b9f9cd60`
- Windows job: https://github.com/rexyll/RobotServoSystem/actions/runs/48982464312/job/150658272354
- Run `48982464312` Checkpoint POSIX dir_fd prototype: Windows HANDLE job success; Ubuntu/macOS jobs still running at time of capture.
- Third-party issue: https://github.com/PIHC-Team/ParaDev/issues/1 (opened 2026-08-17; follow-up measurements Aug 18)
- Third-party PR: https://github.com/PIHC-Team/ParaDev/pull/2 (open, not merged at 2026-12-12)
- Microsoft Q&A contrast: https://learn.microsoft.com/en-us/answers/questions/6055920/setfileinformationbyhandle-filerenameinfo-returns (Oct 30 / moderator reply Nov 2, 2026).