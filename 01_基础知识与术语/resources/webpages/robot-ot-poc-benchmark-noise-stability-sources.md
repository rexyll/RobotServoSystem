# Robot OT PoC Benchmark Noise and Stability Sources

Research date: 2026-12-08. Sources below support measurement methodology only; none constitutes evidence of performance of a deployed robot OT platform.

## Reused SRC-01-0920 — Python pyperf 2.11.0 documentation

- Run benchmark guide: https://pyperf.readthedocs.io/en/latest/run_benchmark.html
- System tuning guide: https://pyperf.readthedocs.io/en/latest/system.html
- Commands and result inspection: https://pyperf.readthedocs.io/en/latest/cli.html
- Current documentation identifies pyperf 2.11.0 (accessed 2026-12-08).
- The run guide describes separate calibration, worker runs, discarded warm-up values and repeated values per worker. It advises collecting enough runs/values, inspecting warnings and distributions, and reducing system jitter before interpreting results. Its documented default process count and repeat settings are pyperf defaults, not a universal required sample size for RobotServoSystem.
- The system guide discusses CPU isolation/pinning, NUMA topology, runnable kernel threads and context switches as possible sources of benchmark noise. The project captures only limited best-effort Linux load/runnable-thread/context-switch observations; it does not configure CPU isolation or change scheduler policy.
- pyperf includes instability detection and statistical comparison utilities. This project does not import pyperf or implement the same inferential comparison; this project reports descriptive robust summaries and requires human review.
- Applicability: Python microbenchmark methodology, not a robot OT SLO or real-time test standard.

## SRC-01-0922 — NIST/SEMATECH Engineering Statistics Handbook, Chapter 2: Measurement Process Characterization

- Official publication page: https://www.nist.gov/publications/nistsematech-engineering-statistics-handbook-chapter-2-measurement-process
- Author: C. M. Croarkin; published 2003-06-01; NIST page updated 2017-02-17; accessed 2026-12-08.
- NIST describes the chapter as covering data collection and statistical analysis for measurement-process repeatability, reproducibility and stability, process control, calibration and uncertainty of reported values.
- Project application: keep within-session repeatability separate from between-session stability; document units, sample count, test conditions and measurement uncertainty/limitations. Do not treat an application-level software benchmark as a calibrated physical instrument.
- Applicability: general measurement-process characterization reference; not a software-specific benchmark pass/fail standard.

## SRC-01-0923 — Google Benchmark User Guide

- Official project documentation: https://github.com/google/benchmark/blob/main/docs/user_guide.md
- Upstream main-branch guide; accessed 2026-12-08.
- The guide documents repetitions with mean and standard-deviation reporting, configurable warm-up time whose observations are excluded from the reported result, and machine context in result preambles.
- Project application: make repetitions, warm-up and machine context explicit in each run record; maintain a separate session history. The project does not depend on Google Benchmark and does not adopt a universal variance threshold from it.
- Applicability: general C++ microbenchmark methodology, not a robot OT performance or safety requirement.

## Project interpretation and limitations

- The local benchmark records each measured repetition separately, while warm-up observations remain separate and excluded from measured repetitions.
- The stability analyzer uses median, sample standard deviation, coefficient of variation, median absolute deviation (MAD), normalized MAD, nearest-rank percentiles, descriptive linear trend and modified-z-score outlier candidates.
- Potential outliers remain in all calculations and are listed for review; they are not auto-deleted.
- Default screening minimums (10 measured repetitions per session and 5 sessions across time) are configurable project-internal review defaults, not NIST/pyperf/Google Benchmark requirements and not a statistical guarantee.
- The analyzer never returns a stability/performance PASS. A result with enough samples remains REVIEW_REQUIRED; insufficient samples are explicitly labelled INSUFFICIENT_SAMPLE.
- CI uses a short two-repetition smoke workload only to test tool behavior. It is not a long-duration stability experiment.
