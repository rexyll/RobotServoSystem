# Win32 wrapper 与 NtSetInformationFile 状态对照（56.279）

## 实验目标

判断 Win32 `SetFileInformationByHandle` 返回 `ERROR_INVALID_PARAMETER (87)` 时，同一源 HANDLE、目标目录 HANDLE、相同重命名缓冲区和对应 Native information class 是否也会在 Native system-service 调用层失败。

## API 与状态字段依据

- Microsoft `NtSetInformationFile` DDI文档列出调用签名、FileHandle / IoStatusBlock / FileInformation / Length / FileInformationClass 参数，并说明 `IO_STATUS_BLOCK` 接收最终完成状态；该文档列出 `FileRenameInformation=10`，并要求源句柄具有 DELETE 权限。文档备注：如果在 user mode 调用，应使用 `NtSetInformationFile` 名称而非 `ZwSetInformationFile`：
  https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/nf-ntifs-ntsetinformationfile
- Microsoft `FILE_INFORMATION_CLASS`枚举定义 `FileRenameInformation=10`、`FileRenameInformationEx=65`，扩展类自 Windows 10 version 1709 起可用：
  https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ne-wdm-_file_information_class
- Microsoft `FILE_RENAME_INFORMATION`结构明确首字段的 union：legacy class解释为 `ReplaceIfExists`，Ex class解释为 `Flags`；并再次列出RootDirectory与相对目标目录的关系：
  https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information

这些文档属于 Windows DDI/结构规范。项目只把 ntdll Native system service 用于受控诊断，不将其用作生产接口。

## 同一输入条件

| 字段 | 值 |
|---|---|
| OS | Windows Server 2025, RtlGetVersion 10.0 build 26100 |
| 文件系统 | C: NTFS |
| source / target | 同一卷、不同目录 |
| RootDirectory | 非空目标目录 HANDLE |
| RootDirectory DesiredAccess | 0xA0 = FILE_TRAVERSE + FILE_READ_ATTRIBUTES |
| source HANDLE access/share | `GENERIC_READ | GENERIC_WRITE | DELETE | READ_CONTROL` / share read-write-delete |
| target HANDLE share | share read-write-delete |
| basename | `cross-dir-root-handle-access-mask` |
| FileNameLength | 88 bytes |
| buffer length | 110 bytes |
| UTF-16 NUL | 追加 |
| legacy / Ex native class | 10 / 65 |

## 观察结果

| Operation | User/Native class | Return | Status mapping | File outcome |
|---|---|---|---|---|
| Win32 wrapper, legacy | FileRenameInfo (3) | FALSE / GetLastError=87 | — | wrapper调用后target尚不存在 |
| Native follow-up, legacy | `NtSetInformationFile`, class 10 | NTSTATUS `0x00000000` | IO_STATUS_BLOCK.Status `0x00000000`; RtlNtStatusToDosError=0 | target出现；target File ID等于原source File ID；source HANDLE最终路径指向target |
| Win32 wrapper, Ex | FileRenameInfoEx (22) | FALSE / GetLastError=87 | — | wrapper调用后target尚不存在 |
| Native follow-up, Ex | `NtSetInformationFile`, class 65 | NTSTATUS `0x00000000` | IO_STATUS_BLOCK.Status `0x00000000`; RtlNtStatusToDosError=0 | target出现；target File ID等于原source File ID；source HANDLE最终路径指向target |

两个 Native 调用均为同步完成（未返回 STATUS_PENDING）；`IO_STATUS_BLOCK.Information=0`。两个 case 的 source File ID在整个调用前后保持不变；CWD恢复成功；source/target cleanup成功；probe root cleanup成功。详细结构化结果见同目录CSV。

## 解释：当前可以收窄到哪里

这次是同一 case 中先调用 Win32 wrapper，立即保存 `GetLastError=87`，然后在同一源 HANDLE、同一目标目录 HANDLE、同一缓冲区地址/字节内容/长度上，调用对应的 Native information class。Native call 返回成功并实际完成 rename，因此：

1. Windows Server 2025 build 26100 / NTFS 本身能够完成这组非空 RootDirectory + 相对 basename 重命名；现有证据不支持“NTFS不支持此形式”。
2. legacy 与 Ex 两种 Native information class 都成功，说明故障不在这两种 Native class 对应的底层 rename 语义本身。
3. Win32 `SetFileInformationByHandle`调用路径与 Native `NtSetInformationFile`调用路径对同一输入产生不同结果。当前最合理的定位是差异位于Win32调用层/参数校验或封送路径，或其向Native服务传递参数的行为；但是没有API内部跟踪，不能声称已经定位到某一个Win32函数或具体字段。
4. Native成功不等于适合用Native接口替代Win32生产代码。它仅是一项诊断证据；应用层应继续使用有正式兼容承诺的API，除非后续有独立的产品/平台支持决策。
5. 不能把这个runner结果直接推广到所有Windows版本、文件系统、minifilter组合或用户生产环境。

## CI 与来源

- Probe commit: `0bc1133c210dec7304f9def360417492a53c7c26`
- Specialized run: https://github.com/rexyll/RobotServoSystem/actions/runs/48981370282
- Windows job: https://github.com/rexyll/RobotServoSystem/actions/runs/48981370282/job/150654794215
- Validation run: https://github.com/rexyll/RobotServoSystem/actions/runs/48981370287
- Windows native probe / MSVC build and execute: success; Linux/macOS dirfd suites: success; broad validate: success.
- This is GitHub-hosted Windows runner evidence, not a local ProcMon/WinDbg capture.