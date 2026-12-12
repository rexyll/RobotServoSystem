# Same-parent RootDirectory 0x81 / no-NUL buffer diagnostic (56.279)

## 背景

Microsoft Q&A于2026-10-30讨论一个same-parent `SetFileInformationByHandle(FileRenameInfo)`返回87的案例。其目录DesiredAccess为0x81（FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES），未包含FILE_TRAVERSE；source含DELETE访问；文件名不含显式NUL，buffer按offset 20 + FileNameLength分配。Microsoft External Staff于2026-11-02回复指出缺少FILE_TRAVERSE是应注意的access差异，但没有证据证明它就是87根因，并建议用WinDbg观察是否进入`ntdll!NtSetInformationFile`。该回复属于Microsoft Q&A，不是正式API规范。

## 本仓库匹配测试

| 字段 | 值 |
|---|---|
| OS / FS | Windows Server 2025 build26100 / NTFS |
| source / target | same parent directory |
| RootDirectory | 非空同目录HANDLE |
| RootDirectory DesiredAccess | 0x81 = FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES |
| RootDirectory share | 0x3 = FILE_SHARE_READ | FILE_SHARE_WRITE |
| RootDirectory open flags | FILE_FLAG_BACKUP_SEMANTICS |
| Source DesiredAccess | GENERIC_READ | GENERIC_WRITE | DELETE |
| Source ShareMode | FILE_SHARE_READ (0x1) |
| Win32 info class | FileRenameInfo (3) |
| Native info class | FileRenameInformation (10) |
| FileName offset / length | 20 / 80 bytes |
| sizeof(FILE_RENAME_INFO) | 24 bytes |
| buffer length | 100 bytes = offset20 + nameBytes80 |
| explicit NUL | no |

## 结果

- Win32 `SetFileInformationByHandle`：FALSE，`GetLastError=87`。
- 同一 source HANDLE、同一 RootDirectory HANDLE、同一零填充结构缓冲区地址/字节和100-byte长度，经`ntdll!NtSetInformationFile` Native class 10：返回NTSTATUS `0x00000000`；IO_STATUS_BLOCK.Status `0x00000000`；Information=0；RtlNtStatusToDosError=0；非pending。
- Native调用完成同目录rename：目标路径出现，source HANDLE最终路径转向目标；target File ID与source HANDLE File ID一致；source identity稳定；临时文件清理与probe root cleanup成功。

## 结论边界

该匹配case显示：在Server 2025 / NTFS上，同目录非空RootDirectory、0x81权限和无显式NUL的buffer，也会被Win32 wrapper以87拒绝，但Native class10能完成操作。因此，这个runner上的87不能简单归因于RootDirectory缺少FILE_TRAVERSE；Native same-parent操作也能接受该结构输入。

WDK `FILE_RENAME_INFORMATION`页面对Native DDI buffer给出`Length >= sizeof(FILE_RENAME_INFORMATION) + FileName bytes`的最小长度说明；本次100-byte输入小于按24+80计算的104 bytes，但Native仍返回成功。应把它记录为该runner观察，不把未满足的DDI长度写成受支持契约。之前的其他对照使用过更大的buffer（例如20+NUL或24+nameBytes），同样观察到Native success。

本结果仅说明同一runner上的层间差异；不定位Win32内部检查函数，不证明所有Windows版本均一样，也不授权生产改用Native接口。

## 复现与来源

- Probe commit: `bc243027e80a353e04dbf64d69a5b4f34fe7ef65`
- Windows job: https://github.com/rexyll/RobotServoSystem/actions/runs/48982896107/job/150659652311
- Checkpoint POSIX dir_fd prototype run: https://github.com/rexyll/RobotServoSystem/actions/runs/48982896107 (all Windows/Linux/macOS jobs success)
- Overall validation run: https://github.com/rexyll/RobotServoSystem/actions/runs/48982896164 (all jobs success)
- Microsoft Q&A: https://learn.microsoft.com/en-us/answers/questions/6055920/setfileinformationbyhandle-filerenameinfo-returns
- WDK DDI structure guidance: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information