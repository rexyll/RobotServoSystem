# Robot OT PoC Benchmark Reproducibility and Comparison Sources

Research date: 2026-12-08. These sources support benchmarking methodology only; they are not evidence of any target robot OT system's performance.

## SRC-01-0920 — Python pyperf 2.11.0 documentation

- Overview: https://pyperf.readthedocs.io/en/latest/
- Running reliable benchmarks: https://pyperf.readthedocs.io/en/latest/run_benchmark.html
- Comparing benchmark suites: https://pyperf.readthedocs.io/en/latest/cli.html#pyperf-compare-to
- Version/page: pyperf documentation currently identifies version 2.11.0; documentation is a live project page.
- Relevant guidance: pyperf can launch multiple worker processes, collect repeated measurements, calculate mean/standard deviation and distribution statistics, detect instability, collect machine/benchmark metadata, and compare suites. Its run guide emphasizes avoiding noisy competing applications, using enough runs/values, and examining stability before interpreting results.
- Comparison caution: pyperf's compare_to applies a two-sample, two-tailed Student t-test at alpha 0.95. This project does not implement or claim that inferential test; its comparator reports descriptive deltas only and leaves acceptance to a separately approved gate.
- Scope: a Python benchmarking toolkit; methodological reference, not a robot OT platform benchmark and not a universal SLO.

## SRC-01-0921 — Google Benchmark User Guide

- URL: https://github.com/google/benchmark/blob/main/docs/user_guide.md
- Version/page: upstream main branch documentation; continuously updated; accessed 2026-12-08.
- Relevant guidance: repetitions, warm-up duration, timing unit and output format are explicit benchmark controls; repeated results can report aggregate statistics; machine context and optional performance counters can be attached to benchmark output.
- Scope: generic C++ microbenchmark framework documentation; not a requirement for this Python PoC and not a target-system performance guarantee.

## Project application

The 56.165 comparator requires synthetic provenance, matching benchmark version, an identical workload fingerprint and an identical environment fingerprint before a pair is considered comparable. Code revisions are reported as the intended independent variable and are not required to match. The result contains relative changes and direction labels only: no universal threshold, pass/fail, statistical significance or production SLO is inferred. The runbook calls for additional repetitions, stable host conditions, and review of all data-quality counters before any performance conclusion.
