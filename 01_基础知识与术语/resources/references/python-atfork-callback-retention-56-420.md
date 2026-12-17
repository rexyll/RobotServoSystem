# Python at-fork callback 引用与生命周期来源（56.420）

访问日期：2026-12-17。

## SRC-01-1213 — Python os.register_at_fork API：没有注销接口

官方文档：

https://docs.python.org/3.15/library/os.html#os.register_at_fork

核对内容：
- `os.register_at_fork()` 接收 before、after_in_parent、after_in_child callable。
- before 按注册逆序调用；parent / child after 按注册顺序调用。
- 只在控制流预期返回 Python interpreter 时调用。
- 官方文档明确说明没有注销已注册函数的方法。

来源等级：E1（Python 官方 API 文档）。

## SRC-01-1213-A — CPython v3.15.2 callback registry 保存与快照逻辑

官方源码：

https://github.com/python/cpython/blob/v3.15.2/Modules/posixmodule.c

核对函数：
- `register_at_forker(PyObject **lst, PyObject *func)`：创建阶段 list 后调用 `PyList_Append(*lst, func)`。
- `run_at_forkers(PyObject *lst, int reverse)`：以 `PyList_GetSlice()` 创建当前阶段快照并遍历副本。
- registry 由 `PyInterpreterState` 保存，分别对应 before、after_in_parent、after_in_child 阶段。

该源码支持“callback 对象留在 interpreter callback list 中”的实现结论；绑定方法的 `__self__` 和闭包 cell 对 owner 的可达性由本地 weakref/GC 实验直接验证。

来源等级：E1（CPython 官方源码，版本固定 v3.15.2）。

## SRC-01-1213-B — CPython C API PyList_Append

官方文档：

https://docs.python.org/3.15/c-api/list.html#c.PyList_Append

核对内容：`PyList_Append(list, item)` 将对象追加到 Python list，语义对应 `list.append(item)`。与 CPython 注册源码结合，可解释 registry 为什么继续持有已注册 callback 对象。

来源等级：E1（Python 官方 C API 文档）。

## 本地实验

- 脚本：`01_基础知识与术语/resources/tools/test_servo_checkpoint_lock_atfork_callback_retention.py`
- 环境：Linux x86_64 / CPython 3.13.5。
- 2/2 unittest 通过，无 skip。
- 脚本 SHA-256：`388b333ea29a970df8f08bda5af0d4b250fdf67f7c66baac5dd4eba67e160b30`。
- Git blob SHA：`6849936abd1d311fe66a1b7edab18c9c1253446e`。

范围：本地结果只说明上述 CPython/Linux 环境中的 Python 对象可达性与临时文件 FD 观察，不证明其他解释器或真实机器人设备资源的行为。
