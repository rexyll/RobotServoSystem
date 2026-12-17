# 56.426 Reference Notes — Shard Skew, Fairness and Cleanup Delay

访问日期：2026-12-17。

## 1. Python id()

- Documentation: https://docs.python.org/3.15/library/functions.html#id
- id(object) returns an integer identity value that is unique and constant for the object's lifetime; after the object's lifetime ends, the same numeric value may be reused for another object.
- This is why id is a registry slot, not a permanent owner identifier. The existing weakref referent identity check remains required.

## 2. Python weak references

- Documentation: https://docs.python.org/3.15/library/weakref.html
- Weak references do not keep referents alive. The registry's shard distribution stores weak references and the sweep removes dead referents.

## 3. Python locks and fork

- Documentation: https://docs.python.org/3.15/library/threading.html#lock-objects
- Documentation: https://docs.python.org/3.15/c-api/threads.html#cautions-about-fork
- The registry cursor and bucket mutation must be synchronized. Fork leaves only the calling thread in the child; application-owned locks require explicit coordination.
- This topic tests cursor progression with a lock-protected synthetic sweep model, not a new OS fork or physical servo experiment.

## 4. Generated evidence

- Local environment: Linux x86_64, kernel 6.18.64, CPython 3.13.5.
- Unit tests: 8 passed, no skips.
- Dataset: 36 rows, 4 mapping strategies × 3 owner counts × 3 shard counts; mapping times are median of 3 repeats.
