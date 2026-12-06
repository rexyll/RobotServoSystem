# Sha, Rajkumar and Lehoczky (1990): Priority Inheritance Protocols

- Source ID: SRC-01-0572
- Authors: Lui Sha, Ragunathan Rajkumar, John P. Lehoczky
- Title: “Priority Inheritance Protocols: An Approach to Real-Time Synchronization”
- Publication: IEEE Transactions on Computers, Vol. 39, No. 9, September 1990, pp. 1175–1185
- DOI: https://doi.org/10.1109/12.57058
- IEEE Xplore: https://ieeexplore.ieee.org/document/57058
- Author/publication record: https://research.ibm.com/publications/priority-inheritance-protocols-an-approach-to-real-time-synchronization
- Accessed: 2026-12-06

## Main contributions

The paper formally studies the Basic Priority Inheritance Protocol (basic PIP) and the Priority Ceiling Protocol (PCP) in a preemptive uniprocessor real-time task model using binary semaphores.

- Basic PIP prevents uncontrolled priority inversion by raising the priority of a task that blocks higher-priority tasks. However, a job may suffer blocking from multiple lower-priority critical sections/resources; blocking is not generally limited to one critical section.
- The paper's PCP adds a system-ceiling admission rule to lock acquisition. Under the paper's stated model and protocol rules, it bounds a task's blocking to at most one lower-priority critical section and prevents deadlocks.
- The paper derives schedulability conditions for periodic tasks under the specified protocol and assumptions.

## Critical applicability boundary

The “at most one lower-priority critical section” theorem is for the paper's defined PCP in its uniprocessor model, with the stated resource-ceiling and lock-admission rules. It must not be attributed automatically to basic PIP, POSIX PTHREAD_PRIO_PROTECT in every implementation, or arbitrary multiprocessor locking systems.

Before using the theorem, confirm the exact protocol variant, binary/semaphore resource model, fixed-priority preemptive scheduler, resource ceilings, nested critical-section rules, and task assumptions. Multiprocessor protocols require separate analysis.

## References

- IEEE DOI: https://doi.org/10.1109/12.57058
- IEEE Xplore: https://ieeexplore.ieee.org/document/57058
- IBM Research publication record: https://research.ibm.com/publications/priority-inheritance-protocols-an-approach-to-real-time-synchronization
