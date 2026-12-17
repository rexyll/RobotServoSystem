# CPython at-fork callback 列表快照参考（56.418）

访问日期：2026-12-17。

## SRC-01-1211 — CPython 3.15.2 callback list snapshot 与动态注册时序

### CPython 官方实现源码

https://github.com/python/cpython/blob/v3.15.2/Modules/posixmodule.c

核对位置：`run_at_forkers(PyObject *lst, int reverse)`。

关键实现：
- 使用 `PyList_GetSlice(lst, 0, PyList_GET_SIZE(lst))` 复制待执行 callback 列表。
- 源码注释说明该副本用于处理 callback 内注册新的 at-fork callback 的情况。
- 当前遍历只访问副本；注册到原列表的新回调不会插入正在执行的阶段。
- `PyOS_BeforeFork`、`PyOS_AfterFork_Parent`、`PyOS_AfterFork_Child` 分别调用该 helper，故三个阶段分别在各自阶段开始时取快照。

### Python 官方 API 文档

https://docs.python.org/3.15/library/os.html#os.register_at_fork

文档说明：
- before callback 逆注册顺序执行；
- after_in_parent / after_in_child callback 按注册顺序执行；
- 常规 subprocess 启动通常不会触发这些 callback；
- 公开 API 没有注销 callback 的接口。

### 解释边界

Python API 文档不规定各阶段 callback 列表的动态注册快照时序。本专题关于“同阶段新 callback 延迟到下一次该阶段执行”以及“before 阶段注册的 after callback 可以加入本次 fork”的结论，来自 CPython v3.15.2 源码解释并由 Linux / CPython 3.13.5 集成测试验证；不是跨解释器 API 保证。

来源等级：E1（CPython 官方源码、Python 官方 API 文档）。
