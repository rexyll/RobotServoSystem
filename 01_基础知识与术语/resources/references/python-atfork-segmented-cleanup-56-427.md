# 56.427 Reference Notes — Fixed-Budget Segmented Weakref Cleanup

访问日期：2026-12-17。

## 1. Python OrderedDict

- Documentation: https://docs.python.org/3.15/library/collections.html#collections.OrderedDict
- OrderedDict supports FIFO removal through popitem(last=False), ordered insertion, and O(1)-average keyed removal. The prototype uses these operations for fixed-size batches and token-based unregister.

## 2. Python weak references

- Documentation: https://docs.python.org/3.15/library/weakref.html
- Weak references do not keep owners alive. The segmented queue stores a weakref and a registration token; a queue node remains until swept or explicitly unregistered, but it does not hold the owner object strongly.

## 3. Python primitive locks

- Documentation: https://docs.python.org/3.15/library/threading.html#lock-objects
- The registry lock serializes entry-map and queue-segment transitions. Snapshot observes entries and queue generation under the same lock.
- Lock hold time measured by the synthetic benchmark includes interpreter work while the primitive lock is held and can be affected by OS scheduling; it is not a real-time upper bound.

## 4. Fork boundary

- Documentation: https://docs.python.org/3.15/c-api/threads.html#cautions-about-fork
- POSIX fork retains only the calling thread in the child; application-owned lock and queue state require explicit coordination.
- This topic tests an in-process registry model and lock-protected snapshot barrier. It does not add a new OS-fork execution test or production at-fork handler.

## 5. Generated evidence

- Local environment: Linux x86_64, kernel 6.18.64, CPython 3.13.5.
- Unit tests: 12 passed, no skip; ResourceWarning promoted to error, 12 passed.
- Benchmark: 27 combinations; 1k / 10k / 50k owners × 10% / 50% / 90% dead × B=16 / 64 / 256; shard_count=64; three repeats per row.
- CSV contains medians for registration, first batch, full cleanup, snapshot, cleanup calls, maximum batch, maximum lock hold and cleanup peak delta.
