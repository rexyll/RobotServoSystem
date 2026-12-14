# Reference: Linux flock(2), lock waiter semantics and separate kernel rw-semaphore primitive

## Linux flock(2)
- Title: flock(2) — Linux manual page
- URL: https://www.man7.org/linux/man-pages/man2/flock.2.html
- Accessed: 2026-12-14

Relevant documented behavior (paraphrased):
- Multiple processes may hold shared locks on one file at the same time.
- Only one exclusive lock may be held at a time; shared and exclusive locks cannot coexist.
- A request may block when an incompatible lock is held; LOCK_NB requests nonblocking behavior.
- flock() locks are advisory.
- The documented interface describes compatibility and blocking, but does not specify FIFO waiter ordering, writer priority, or a maximum wait bound.

## Linux kernel file-lock implementation source
- File: fs/locks.c
- URL: https://github.com/torvalds/linux/blob/master/fs/locks.c
- Accessed: 2026-12-14

The source comments describe applied and waiting file locks and the kernel waiter/dependency trees. This is implementation context, not a cross-version fairness contract. The experiment records actual blocked entries in /proc/locks for the tested kernel and does not infer a portable ordering guarantee from that view.

## Separate primitive: rw_semaphore / rwlock_t
- URL: https://www.kernel.org/doc/html/latest/locking/locktypes.html

Fairness notes in the kernel locking documentation concern kernel-internal rw_semaphore / rwlock_t implementations (and distinguish PREEMPT_RT behavior). They are different synchronization primitives from user-space flock(2) and must not be used as evidence that file flock is fair or writer-preferring.

## Scope note
No source cited here establishes a universal starvation outcome for all Linux kernels or filesystems. The project report separates man-page contract, implementation inspection, and finite experimental observations.
