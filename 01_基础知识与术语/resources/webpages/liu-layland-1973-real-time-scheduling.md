# Liu and Layland (1973): Real-Time Scheduling Algorithms

- Source ID: SRC-01-0568
- Authors: C. L. Liu and James W. Layland
- Title: “Scheduling Algorithms for Multiprogramming in a Hard-Real-Time Environment”
- Publication: Journal of the ACM, 20(1), 46–61, January 1973
- DOI: https://doi.org/10.1145/321738.321743
- Publisher: Association for Computing Machinery (ACM)
- Bibliographic verification: ACM DOI metadata and NASA NTRS reprint record; accessed 2026-12-06.

## Technical relevance

The paper studies periodic real-time task scheduling on a single processor. It establishes foundational results for fixed-priority scheduling and dynamic priority assignment by deadline. The classic Liu–Layland utilization bound for rate-monotonic scheduling is a sufficient schedulability test under its stated task and processor assumptions; it is not a universal utilization threshold for arbitrary task sets or multicore platforms. Earliest-deadline-first scheduling can achieve full processor utilization in the classical idealized uniprocessor model with implicit deadlines.

## Application boundary

- The classical results assume a uniprocessor scheduling model and idealized periodic independent tasks; they do not by themselves cover multicore cache/bus interference, blocking, release jitter, self-suspension, non-preemptive sections, interrupt load, or EtherCAT timing.
- A utilization-bound pass is a sufficient result under the applicable assumptions, not proof that a real robot's entire command-to-actuation chain meets its deadline.
- For constrained deadlines, blocking, and implementation-specific interference, use a matching response-time or demand-bound analysis rather than applying the classic bound blindly.
- The project retains bibliographic metadata and an original technical summary; it does not reproduce the copyrighted paper.

## References

- ACM DOI: https://dl.acm.org/doi/10.1145/321738.321743
- NASA NTRS record: https://ntrs.nasa.gov/citations/19730036159
