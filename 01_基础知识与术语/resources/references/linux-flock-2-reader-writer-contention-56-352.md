# Reference: Linux flock(2) reader / writer contention
- Title: flock(2) — Linux manual page
- URL: https://man7.org/linux/man-pages/man2/flock.2.html
- Accessed: 2026-12-14

## Relevant documented behavior (paraphrased)
- Multiple processes can hold shared locks on the same file.
- Only one exclusive lock can be held at a time; a file cannot have shared and exclusive locks simultaneously.
- An incompatible lock request may block; LOCK_NB requests nonblocking behavior.
- flock locks are advisory.
- The interface documents lock compatibility and blocking behavior but does not specify a FIFO waiter order, writer priority, or maximum wait duration.

## Applied interpretation
The test report records the actual Linux runner queue order as empirical output only. Absence of a documented FIFO contract is not proof of one specific scheduler implementation; do not generalize a finite run to all filesystems or Linux versions.
