# Cross-directory RootDirectory with WDK-minimum FILE_RENAME_INFO buffer（56.279）

## 目的

核对此前所有Win32 wrapper vs Native A/B是否因为缓冲区仅按`offsetof(FileName)+nameBytes+NUL`分配而比WDK minimum少4 bytes，导致`SetFileInformationByHandle`返回87。

## 固定输入

- OS：Windows Server 2022 build20348与Windows Server 2025 build26100；文件系统均为NTFS。
- 跨目录、同卷；source与target basename固定为`cross-dir-root-handle-access-mask`；RootDirectory为目标目录HANDLE。
- RootDirectory DesiredAccess=`FILE_TRAVERSE | FILE_READ_ATTRIBUTES`（0xA0）；ShareMode为探针profile 0x7（READ|WRITE|DELETE）。
- `sizeof(FILE_RENAME_INFO)=24`，`offsetof(FileName)=20`，`FileNameLength=88 bytes`。
- Buffer length按`sizeof(FILE_RENAME_INFO) + FileNameLength + sizeof(wchar_t NUL)`分配，即24+88+2=114 bytes；尾部零填充保留；FileNameLength只计文件名字节88。
- Legacy `FileRenameInfo`/native class10；Extended `FileRenameInfoEx` Flags=0 / native class65。

## 两个Windows版本观测

| OS | Win32 class | Win32结果 | Native class | Native NTSTATUS / IO_STATUS | 文件结果 |
|---|---|---|---|---|---|
| Server 2022 build20348 | FileRenameInfo (3) | FALSE / 87 | 10 | STATUS_SUCCESS / 0 | target出现，File ID匹配source |
| Server 2022 build20348 | FileRenameInfoEx (22) | FALSE / 87 | 65 | STATUS_SUCCESS / 0 | target出现，File ID匹配source |
| Server 2025 build26100 | FileRenameInfo (3) | FALSE / 87 | 10 | STATUS_SUCCESS / 0 | target出现，File ID匹配source |
| Server 2025 build26100 | FileRenameInfoEx (22) | FALSE / 87 | 65 | STATUS_SUCCESS / 0 | target出现，File ID匹配source |

四个Native调用均非pending，IO_INFORMATION=0、RtlNtStatusToDosError=0。Native调用紧跟同一个Win32调用之后，复用相同source HANDLE、target directory HANDLE、buffer address/bytes/length及对应Native information class；目标出现，File ID与source一致，source HANDLE最终路径指向target，CWD恢复和cleanup成功。

## 结论

缓冲区已满足WDK DDI minimum length，legacy和Ex Win32 wrapper仍在两个Windows Server版本上返回87；相同输入经Native service仍成功。因此，“此前buffer少4 bytes”不能解释跨目录Win32 87，也不影响先前观察到的wrapper/native路径结果差异。

这仍不能证明Win32 API根因是某一个字段，也不能确认其具体内部校验函数；尚需WinDbg/API调用边界跟踪。Native service保持诊断用途，不进入生产。

## CI / 归档

- Probe commit: `591fa46614b3ec1e8efff5acea4abf41286cf1cd`
- Server 2025 job: https://github.com/rexyll/RobotServoSystem/actions/runs/48984773964/job/150665614885
- Server 2022 job: https://github.com/rexyll/RobotServoSystem/actions/runs/48984773964/job/150665614574
- Prototype run `48984773964`: Windows 2022/2025, macOS and Ubuntu all success.
- Overall validation `48984773900`: all jobs success.
- This is hosted-runner evidence, not local deployment verification.