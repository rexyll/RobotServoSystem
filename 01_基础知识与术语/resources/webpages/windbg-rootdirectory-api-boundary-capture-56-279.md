# WinDbg 采集 Win32 SetFileInformationByHandle / NtSetInformationFile 边界证据（56.279）

## 目标

当前hosted runner已证明：在Windows Server 2022 build20348和Server 2025 build26100 / NTFS上，跨目录非空RootDirectory + 相对basename输入经Win32 `FileRenameInfo`(3) / `FileRenameInfoEx`(22)均返回87；同一HANDLE/缓冲区经Native class10/65成功。下一步必须在用户实际Windows环境确认Win32 wrapper是否进入`ntdll!NtSetInformationFile`，并检查是否重写/筛查information class、buffer length或结构字段。

Microsoft Learn说明WinDbg可进行user-mode实时调试；`bp`/`bu`用于设置解析后/延迟符号断点，`x`检查模块符号，`.logopen /t`记录调试命令和响应。来源：

- Get Started with WinDbg User-Mode Debugger: https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/getting-started-with-windbg
- bp, bu, bm (Set Breakpoint): https://learn.microsoft.com/en-us/windows-hardware/drivers/debuggercmds/bp--bu--bm--set-breakpoint-
- x (Examine Symbols): https://learn.microsoft.com/en-us/windows-hardware/drivers/debuggercmds/x--examine-symbols-
- .logopen (Open Log File): https://learn.microsoft.com/en-us/windows-hardware/drivers/debuggercmds/-logopen--open-log-file-

## 安全边界

- 只对隔离的`win32_file_rename_rootdirectory_native_probe.exe`运行，不附加生产服务或正在写checkpoint的进程。
- 使用x64 WinDbg调试x64探针；以普通用户身份调试由同一用户启动的进程即可，若本机权限策略要求提升则按本机策略执行。
- 探针仅在临时目录创建/重命名自有测试文件；不传入任意用户路径、不使用已有文件作为替换目标。
- 不在生产代码中引入Native API。WinDbg捕获只用于识别Win32到Native的调用边界。

## 启动和符号

在x64 WinDbg中启动隔离探针（不要使用“启动后再附加”的方式，否则可能错过初始化阶段）。待WinDbg停在进程初始断点后，将命令模板文件checkout到本机，在命令窗口使用`$$<`按原样执行：

```text
$$< C:\work\RobotServoSystem\01_基础知识与术语\resources\tools\windbg_rootdirectory_capture_commands.txt
```

`$$<`会逐行读取并执行脚本中的调试器命令；模板中的说明行以`$$`开头。不要使用`$$><`运行这份含多行注释的模板，因为`$$><`会把换行折叠成分号，而分号会终止`$$`注释并把后面的说明文本解析为命令。Microsoft文档：
- `$$<` / `$$><`运行脚本文件：https://learn.microsoft.com/en-us/windows-hardware/drivers/debuggercmds/-----------------------a---run-script-file-
- `$$`注释语法：https://learn.microsoft.com/en-us/windows-hardware/drivers/debuggercmds/-----comment-specifier-
- 分号是命令分隔符：https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/----command-separator-

脚本会配置符号、开启日志、安装KernelBase/ntdll延迟断点，最后执行`g`继续目标进程。首次命中断点后，按下方各节列出的手动命令操作。

如果`x kernelbase!*SetFileInformationByHandle*`未找到符号，先确认KernelBase模块是否加载、符号是否下载；再对`kernel32`和`KernelBase`导出做检查。不要仅因某一个符号别名未解析就将其解释为wrapper没有执行。

## Win32 wrapper入口断点

x64 Windows调用约定下，`SetFileInformationByHandle`入口寄存器参数为：RCX=source HANDLE、RDX=Win32 `FILE_INFO_BY_HANDLE_CLASS`、R8=buffer pointer、R9=buffer length。进入断点后逐项检查：

```text
.printf "\n=== WIN32 WRAPPER ENTRY ===\n"
r rcx rdx r8 r9
r @$t4 = poi(@rsp)
bp /1 @$t4
!handle @rcx f
!handle poi(@r8+8) f
dd @r8 L5
db @r8 L@r9
du @r8+14
kb
```

`FILE_RENAME_INFO` x64布局：RootDirectory在偏移0x08；FileNameLength在0x10；FileName在0x14。对完整WDK-minimum跨目录case，`R9=114` bytes；`db @r8 L@r9`按当前调用实际长度转储，不会越过较短的其它case buffer。`RDX`预期legacy=3或extended=22。`@$t4`保存wrapper return address，使用`bp /1 @$t4`设置one-shot断点，命中后自动删除。

对wrapper return address设置的断点使用`bp /1 @$t4`，命中后会自动删除，避免后续重命名case反复触发。此选项由WinDbg `bp`命令正式支持，见：https://learn.microsoft.com/en-us/windows-hardware/drivers/debuggercmds/bp--bu--bm--set-breakpoint-。


## Native service入口与返回

在`ntdll!NtSetInformationFile`入口，x64前四个参数依次在RCX/RDX/R8/R9：FileHandle、IO_STATUS_BLOCK*、FileInformation、Length；第五个参数`FILE_INFORMATION_CLASS`位于入口栈`[RSP+0x28]`。在入口手动执行：

```text
.printf "\n=== NATIVE SERVICE ENTRY ===\n"
r rcx rdx r8 r9
r @$t0 = @rdx
r @$t1 = @r8
r @$t2 = @r9
r @$t3 = poi(@rsp+28)
? @$t3
!handle @rcx f
!handle poi(@r8+8) f
dd @r8 L5
db @r8 L@r9
du @r8+14
kb
gu
.printf "\n=== NATIVE SERVICE RETURN ===\n"
r eax
dd @$t0 L1
dq @$t0+8 L1
g
```

Native class预期legacy=10、Ex=65。`EAX`为函数返回NTSTATUS；`IO_STATUS_BLOCK.Status`位于保存的`@$t0`首DWORD；x64 `Information`位于`@$t0+8`。`kb`调用栈非常关键：若栈中出现`KERNELBASE!SetFileInformationByHandle`，这是wrapper路径内的Native call；若调用者是探针的`invoke_nt_set_information_file_diagnostic`，则是wrapper失败后的显式Native诊断调用。

在wrapper return断点处检查：

```text
.printf "\n=== WIN32 WRAPPER RETURN ===\n"
r eax
kb
g
```

探针会立即调用`GetLastError`并将结果写入自身日志；保留该日志与WinDbg log的时间顺序，以便对应同一case。

## 解释矩阵

| 观察 | 可得结论 | 下一步 |
|---|---|---|
| wrapper入口已命中，但返回前没有任何`NtSetInformationFile`入口 | Win32路径在进入Native service前就拒绝或走了不同内部路径 | 检查wrapper入口寄存器和返回值；必要时对KernelBase入口指令单步/反汇编 |
| wrapper调用Native class，参数与Win32 buffer一致，Native返回STATUS_SUCCESS，但wrapper最终FALSE/87 | Win32 wrapper内部后续处理/返回映射与Native结果不一致 | 跟踪Native返回后wrapper指令及最后错误设置点 |
| wrapper调用Native时information class、Length或结构字段与入口不一致 | wrapper存在参数转换/结构封送差异 | 逐字段比较Win32入口与Native入口快照 |
| wrapper的Native调用返回非零NTSTATUS | 根因在进入Native后的路径或其环境依赖，之前的显式Native调用可能具有不同HANDLE状态/时序 | 比较两个Native调用的HANDLE、IO_STATUS_BLOCK、buffer及栈；进一步检查过滤驱动/文件系统栈 |

不能仅凭`GetLastError=87`推断内部没有系统调用；必须以Native入口断点和调用栈作为证据。若没有可用符号，应归档`lm`、`x`输出并使用模块偏移/导出检查，不猜测地址。

## 必须保存的输出

- OS版本/build（`vertarget`）与文件系统；
- Win32入口的source HANDLE、Win32 information class、buffer length、RootDirectory HANDLE、FileNameLength、buffer bytes；
- Native入口是否命中、调用栈来自KernelBase还是探针直接诊断、Native class/Length/RootDirectory/FileNameLength和buffer bytes；
- Native返回NTSTATUS、IO_STATUS_BLOCK.Status/Information；
- Win32 BOOL返回和探针立即捕获的GetLastError；
- 最终source/target File ID和cleanup结果。

命令模板：`resources/tools/windbg_rootdirectory_capture_commands.txt`。

## 当前状态

本仓库没有用户本地Windows主机的WinDbg实时会话或trace文件。该命令清单仅为采集方案，尚未运行；不要将它记作已经取得的本机证据。Native调用仍只限隔离诊断，生产writer、checkpoint/lock协议与POSIX API均不改动。