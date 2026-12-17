# 56.423 Reference Notes — Failure Aggregation and Idempotent Fork Recovery

访问日期：2026-12-17。

## 1. Python weak references

- Documentation: https://docs.python.org/3.15/library/weakref.html
- Weak references do not keep their referents alive. The identity registry also compares the live referent by object identity after id(owner) lookup so that a recycled numeric id cannot be treated as the old object.

## 2. Python at-fork callback contract

- Documentation: https://docs.python.org/3.15/library/os.html#os.register_at_fork
- This task tests process-local parent/child state created by fork and one-shot dispatch state. Exact callback runner exception behavior remains a CPython implementation detail documented in prior source SRC-01-1215.

## 3. Python collection types

- Documentation: https://docs.python.org/3.15/library/collections.html#collections.OrderedDict
- OrderedDict supports explicit ordering and move_to_end / popitem behavior used for bounded least-recently-updated failure key eviction.

## 4. Generated evidence

- Local runtime: Linux x86_64 / CPython 3.13.5.
- py_compile passed; unittest 7/7 passed, no skips.
- Data matrix: python-atfork-dispatch-failure-idempotence-56-423.csv.
