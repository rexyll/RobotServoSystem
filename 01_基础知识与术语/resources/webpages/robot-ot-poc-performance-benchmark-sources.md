# Robot OT PoC Performance Benchmark Sources

Research date: 2026-12-08. Prefer current official project/specification material. The URLs below are references for methodology, not evidence that any target deployment has been tested.

## SRC-01-0915 — OpenTelemetry Collector Performance
URL: https://opentelemetry.io/docs/collector/performance/
Official guidance: create a known-workload baseline; measure CPU, memory, throughput, telemetry delivery and queue utilization; record Collector version/distribution, config, CPU/memory resources, signal/data volume/workload, duration/warm-up and export destination; change one configuration variable at a time. Lower CPU/memory is not an improvement if less data is delivered. This repo adds a synthetic local-process microbenchmark only; target Collector performance must be measured with the exact target binary/configuration.

## SRC-01-0916 — OpenTelemetry Collector Scaling
URL: https://opentelemetry.io/docs/collector/scaling/
Scaling should follow the workload and signal mix. Monitor queue size/capacity, backlogs, export errors and backend latency. More Collector workers do not solve a slow backend or saturated network and may make overload worse. The documentation discusses queue occupancy as a scale signal; its example percentages are operational guidance, not a universal robot OT acceptance threshold. Thresholds remain site/architecture-specific.

## SRC-01-0917 — OpenTelemetry Collector Resiliency
URL: https://opentelemetry.io/docs/collector/resiliency/
The sending queue, retry/backoff, queue capacity and optional persistent storage affect delivery during endpoint unavailability. Memory-only queueing does not survive process restart; full queues and retry time limits can cause drops. The repo's 56.163 simulator is in-memory and does not validate WAL, process crash recovery or product-specific retries. Any real queue/WAL claim requires a target product/version test and recovery evidence.

## SRC-01-0918 — Prometheus Histograms and Summaries
URL: https://prometheus.io/docs/practices/histograms/
Histograms expose bucketed observations and can be aggregated across instances; summary quantiles generally cannot be averaged into a meaningful global percentile. Histogram quantile estimates depend on bucket design/resolution, so percentile reporting must record the estimator and its limits. The Python benchmark uses nearest-rank over a finite sample for repeat-level and event-validation quantiles; those values are not Prometheus histogram estimates or a substitute for a time-windowed service SLI.

## SRC-01-0919 — OpenTelemetry Performance Benchmark of API
URL: https://opentelemetry.io/docs/specs/otel/performance-benchmark/
The benchmark specification describes repeatable throughput/CPU/memory measurement, fixed span characteristics, separate receiver behavior and multiple repetitions (suggested ten or more for its benchmark design). It is specific to OTel API instrumentation, not a robot OT platform SLO. This repo borrows the reproducibility principles only; it does not reproduce that benchmark.

## Reused sources
- SRC-01-0883 — NIST SP 800-82 Rev. 3, Guide to Operational Technology (OT) Security: OT has distinct performance, reliability and safety constraints. https://csrc.nist.gov/pubs/sp/800/82/r3/final
- SRC-01-0910 — OTLP Specification 1.12.0: partial success, retryable/non-retryable failures, bounded size and exponential backoff behavior. https://opentelemetry.io/docs/specs/otlp/
- SRC-01-0915 to 0919 are official online documentation/specifications; pages may evolve. Recheck target versions and published stability before implementation.
