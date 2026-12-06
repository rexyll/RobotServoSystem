# Linux SCHED_DEADLINE: EDF and Constant Bandwidth Server

- Source ID: SRC-01-0569
- Publisher: Linux kernel documentation
- Title: “Deadline Task Scheduling”
- URL: https://docs.kernel.org/scheduler/sched-deadline.html
- Related user-space interface: sched(7), https://man7.org/linux/man-pages/man7/sched.7.html
- Kernel documentation version checked: v6.15; accessed 2026-12-06.

## Technical relevance

Linux SCHED_DEADLINE implements an Earliest Deadline First (EDF) scheduling policy augmented with the Constant Bandwidth Server (CBS) mechanism. A task is configured with runtime, relative deadline and period parameters. The kernel performs an admission test when a task is configured or changed; CBS throttles a task that attempts to exceed its configured runtime, limiting interference with other deadline tasks.

The interface requires:

`sched_runtime <= sched_deadline <= sched_period`

The three values describe a reservation and timing constraint; they are not interchangeable with a task's measured average execution time, measured maximum, or a proven WCET unless the application has separately justified the chosen budget.

## Application boundary

- Linux SCHED_DEADLINE is an implementation of GEDF with CBS; it is not synonymous with fixed-priority SCHED_FIFO/SCHED_RR.
- Admission control applies to the set of SCHED_DEADLINE reservations under the kernel's scheduling model. It does not prove the full robot command-to-actuation chain, external bus timing, drive firmware execution, or mechanical response.
- Multiprocessor GEDF behavior and bandwidth isolation must be interpreted using the documented kernel version and root-domain/cpuset configuration.
- Do not infer hard real-time guarantees merely from setting the policy. The runtime budget, deadline, period, affinity/partitioning, kernel configuration and interference model must all be justified.
- This project stores a concise original summary and official links, not a mirror of Linux documentation.

## References

- Linux kernel documentation: https://docs.kernel.org/scheduler/sched-deadline.html
- Linux man-pages sched(7): https://man7.org/linux/man-pages/man7/sched.7.html
