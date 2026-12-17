# 56.425 Reference Notes — Eager and Sharded Cleanup

访问日期：2026-12-17。

## 1. Python weakref

- Documentation: https://docs.python.org/3.15/library/weakref.html
- Weak references do not keep referents alive. A callback, when supplied to weakref.ref, is invoked when the referent is about to be finalized; callback exceptions cannot propagate as ordinary caller exceptions.
- This supports evaluating both dead-reference cleanup and the risk of invoking application work from a weakref callback while registry lifecycle operations are active.

## 2. Python threading locks

- Documentation: https://docs.python.org/3.15/library/threading.html#lock-objects
- Primitive Lock.acquire blocks until a release makes the lock available; unlike RLock it is not reentrant for the same thread.
- A weakref callback that re-enters code which attempts to acquire a currently held primitive registry lock can therefore deadlock; this benchmark design avoids installing callbacks and performs tombstone cleanup at explicit locked maintenance points.

## 3. Fork and lock state

- Documentation: https://docs.python.org/3.15/c-api/threads.html#cautions-about-fork
- On POSIX fork, only the calling thread survives in the child; locks held by vanished threads may never be released. CPython reinitializes its own locks for os.fork(), but application-owned locks still require application coordination.
- This task tests registry-level lock barriers only; it does not claim a new physical or OS-level fork run.

## 4. Benchmark evidence

- Local environment: Linux x86_64, kernel 6.18.64, CPython 3.13.5.
- Dataset has 24 rows: 2 strategies × 3 registry sizes × 4 dead ratios; every point is the median of 3 repeats.
- Timer and memory measurements are synthetic Python microbenchmarks, not production servo-cycle measurements.
