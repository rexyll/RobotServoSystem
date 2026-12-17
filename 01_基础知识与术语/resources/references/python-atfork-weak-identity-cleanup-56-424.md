# 56.424 Reference Notes — Weak Identity Registry Cleanup

访问日期：2026-12-17。

## 1. Python weakref

- Documentation: https://docs.python.org/3.15/library/weakref.html
- Weak references do not keep referents alive; weakref access returns the live referent or None after it is gone.
- The tested id-slot defense compares the referent using object identity, not equality.

## 2. Python at-fork lifecycle

- Documentation: https://docs.python.org/3.15/library/os.html#os.register_at_fork
- Dispatcher snapshot is created before fork, then released by the parent or child after hook. Locking around explicit register/unregister and snapshot construction prevents a partial application registry mutation from being captured.

## 3. Generated evidence

- Local runtime: Linux x86_64 / CPython 3.13.5.
- py_compile passed; unittest 7/7 passed; repeated run with ResourceWarning promoted to error passed 7/7.
- The id-reuse tests inject a stale weakref at a numeric slot deterministically; they do not claim that CPython's allocator actually reused an object id during the test.
