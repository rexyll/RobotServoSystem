# CPython at-fork callback 重复注册参考（56.419）

访问日期：2026-12-17。

## SRC-01-1212 — CPython 3.15.2 at-fork registration list append and no de-duplication

### CPython 官方源码

https://github.com/python/cpython/blob/v3.15.2/Modules/posixmodule.c

核对函数：`register_at_forker(PyObject **lst, PyObject *func)`。

核心路径：
- 若 func 为 NULL，不做注册。
- 若列表尚未创建，则新建空列表。
- 最后直接执行 `PyList_Append(*lst, func)`。
- 此注册路径没有按 callable identity 查找、去重、替换或注销已有 entry 的逻辑。

`run_at_forkers()` 每个阶段先复制列表，再遍历快照。故 callback 在运行时向原列表追加自身，不会改变本轮遍历长度，但会影响下一次同阶段 fork。

### Python 官方 API 文档

https://docs.python.org/3.15/library/os.html#os.register_at_fork

文档定义 before 回调逆注册顺序、parent/child after 回调按注册顺序执行，并明确说明没有注销 callback 的接口。API 文档没有保证注册时进行 callable identity 去重。

### 解释边界

“同一 callable 被注册两次会执行两次”由 CPython 实现的列表追加行为与独立进程实测支持。Python API 未承诺所有解释器都采用相同数据结构或完全相同内部策略；不要将 CPython 源码级观察推广为语言规范。

来源等级：E1（CPython 官方源码与 Python 官方 API 文档）。
