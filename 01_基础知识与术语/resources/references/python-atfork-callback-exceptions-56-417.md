# CPython at-fork callback 异常处理参考（56.417）

访问日期：2026-12-17。

## SRC-01-1210 — CPython 3.15.2 at-fork callback exception handling

CPython 3.15.2 源码：
https://github.com/python/cpython/blob/v3.15.2/Modules/posixmodule.c

Python C API：
https://docs.python.org/3.15/c-api/exceptions.html#c.PyErr_FormatUnraisable

Python sys 文档：
https://docs.python.org/3.15/library/sys.html#sys.unraisablehook

实现要点（CPython v3.15.2）：
- `run_at_forkers()` 复制 callback 列表，然后按要求反向或正向逐项调用。
- callback 调用返回异常时，源码调用 `PyErr_FormatUnraisable("Exception ignored in atfork callback %R", func)`，继续循环，不把该异常作为普通异常向 `os.fork()` 调用者传播。
- `PyErr_FormatUnraisable()` 通过 `sys.unraisablehook()` 报告无法正常传播的异常。
- 该实现细节说明 CPython 3.15.2 中 before/after callback 的异常不会自动取消 fork，也不会自动跳过后续 callback。

来源等级：E1（CPython v3.15.2 官方源码、Python 官方 C API 与 sys 文档）。
注意：Python os.register_at_fork API 文档定义调用阶段与顺序，但未把上述异常处理作为跨实现保证。本专题结论仅归属于核对到的 CPython 实现与本地测试版本。
