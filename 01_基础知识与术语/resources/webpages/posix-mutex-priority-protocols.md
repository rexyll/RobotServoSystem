# POSIX Mutex Priority Protocols: NONE, INHERIT and PROTECT

- Source ID: SRC-01-0571
- Primary interface: pthread_mutexattr_setprotocol()
- Reference documentation: Oracle Solaris pthread mutex protocol manual
- URL: https://docs.oracle.com/cd/E86824_01/html/E54766/pthread-mutexattr-setprotocol-3c.html
- Related Open Group interface: https://pubs.opengroup.org/onlinepubs/9799919799/functions/pthread_mutexattr_setprotocol.html
- Accessed: 2026-12-06

## Protocol semantics

POSIX exposes three mutex protocol attributes:

- PTHREAD_PRIO_NONE: mutex ownership does not alter the owner thread's scheduling priority.
- PTHREAD_PRIO_INHERIT: when a higher-priority thread blocks on a mutex, its owner executes at the higher of its assigned priority and the highest priority of relevant waiters. Inheritance may propagate recursively when the owner blocks on another PI mutex.
- PTHREAD_PRIO_PROTECT: while a thread owns one or more protect mutexes, its execution priority is raised to at least the highest configured priority ceiling among those mutexes, whether or not a waiter is currently blocked.

The protocol attribute is configured on the mutex attributes before mutex initialization. The application must check the return value of the configuration call and confirm that the target implementation supports the requested protocol.

## Important terminology boundary

The POSIX PTHREAD_PRIO_PROTECT interface describes priority-ceiling behavior. It should not be casually equated with every textbook variant named Priority Ceiling Protocol (PCP), Immediate Ceiling Priority Protocol (ICPP), or Stack Resource Policy (SRP). Those protocols have distinct admission/blocking rules and theorem assumptions. When claiming a specific blocking bound or deadlock-prevention property, name the exact protocol variant and prove that its resource ceilings and locking rules are followed.

## Engineering limits

- Priority inheritance and priority protection are different mechanisms; neither should be assumed for a default mutex.
- POSIX API availability and semantics do not imply that every OS/libc combination implements both options.
- The implementation may reject an unsupported protocol. Treat ENOTSUP and other errors as configuration failures, not as permission to silently fall back to PTHREAD_PRIO_NONE.
- PI/ceiling mechanisms do not replace bounded critical sections, lock-order design, deadlock analysis or target-platform testing.

## Reference

- Oracle Solaris pthread_mutexattr_setprotocol(3C): https://docs.oracle.com/cd/E86824_01/html/E54766/pthread-mutexattr-setprotocol-3c.html
- The Open Group pthread_mutexattr_setprotocol interface: https://pubs.opengroup.org/onlinepubs/9799919799/functions/pthread_mutexattr_setprotocol.html
