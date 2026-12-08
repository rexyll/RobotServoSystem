# 术语与证据边界审查：56.175 Linux目标卷只读盘点器

审查日期：2026-12-08

- read-only host inventory：仅读取目标路径stat/statvfs、当前进程mountinfo、OS release和本进程身份元数据；报告写入一个由调用者指定且不位于目标目录、且在不同st_dev设备上的新JSON证据文件。
- f_bfree vs f_bavail：总空闲块与非特权进程可用块口径不同；应分别记录，不互换。
- f_ffree vs f_favail：总空闲文件项与非特权进程可用文件项口径不同；某些文件系统可能不报告inode容量，必须显式标为不支持。
- mount namespace：/proc/self/mountinfo只反映当前进程所在的挂载命名空间；容器内部视角不必等同宿主机。
- permission observation：os.access反映当前进程的访问检查，不是实际写入或Collector service账户已验证；需在正确service identity下运行，或单独核验身份。
- durability claim：工具不会写目标卷、调用fsync、制造掉电或检查存储控制器缓存；不能据此声称fsync、硬件掉电保护或持久性通过。
- quota/CSI/cloud snapshot：statvfs与mountinfo不足以确定project/user/container quota、StorageClass/PVC/PV/CSI volume ID、快照/卷组快照支持，需要平台专用只读查询和版本化证据。
- evidence output isolation：报告父目录必须与目标目录位于不同st_dev设备；这可防止报告文件占用被检查卷的空间，但不能证明存储系统、账号、站点、身份域或删除管理域独立。
- secret redaction：mount options/source中常见password/token/credential/userinfo值做脱敏，但使用者仍需在外发前检查全部报告字段，不得将报告当作脱敏认证。

严格边界：不执行目录写探针、不修改挂载/权限、不查询网络、不调用Kubernetes/CSI/云API、不接触Collector/OT网络；工具不得代替现场审批。
