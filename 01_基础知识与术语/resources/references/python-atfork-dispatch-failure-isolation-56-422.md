# 56.422 Reference Notes — at-fork Dispatcher Failure Isolation

访问日期：2026-12-17。

## 1. CPython 3.15.2 implementation

- Source: https://github.com/python/cpython/blob/v3.15.2/Modules/posixmodule.c
- Exact function: run_at_forkers(PyObject *lst, int reverse).
- Verified behavior: each callback in the copied callback list is invoked separately. When a callback returns an error, CPython calls PyErr_FormatUnraisable() and proceeds with the next callback in the outer list.
- Interpretation boundary: this outer loop does not resume a Python dispatcher callback's own inner owner loop after an owner hook exception. Owner-level isolation must be implemented inside the dispatcher.

## 2. Python os.register_at_fork API

- Documentation: https://docs.python.org/3.15/library/os.html#os.register_at_fork
- The API defines before, after_in_parent and after_in_child callback points and their ordering. Python documents that these callbacks run for fork paths that return control to the Python interpreter; a typical subprocess launch does not trigger them. There is no public way to unregister a callback.

## 3. Python sys.unraisablehook retention warning

- Documentation: https://docs.python.org/3.15/library/sys.html#sys.unraisablehook
- The unraisable-hook argument exposes exception type, value, traceback, error message and the object that caused the exception.
- Python explicitly warns that retaining exc_value in a custom hook can create a reference cycle and retaining object can resurrect an object being finalized.
- Design implication: diagnostic retention should prefer bounded scalar metadata and must not keep exception instances, traceback objects, owner objects, or owner repr strings.

## 4. Evidence generated in this task

- Local execution: Linux x86_64 / CPython 3.13.5.
- py_compile: passed.
- unittest: 6 tests passed, no skip.
- The actual fork tests use isolated subprocess helpers so callback registration and fork side effects do not leak into the parent test runner.
- Data matrix: python-atfork-dispatch-failure-isolation-56-422.csv.
