# Linux Kernel：BPF 与 perf Ring Buffer

- 来源：Linux kernel documentation, BPF ring buffer、Perf ring buffer、Perf events and tool security。
- URLs：
  - https://docs.kernel.org/bpf/ringbuf.html
  - https://docs.kernel.org/userspace-api/perf_ring_buffer.html
  - https://docs.kernel.org/admin-guide/perf-security.html
- 访问日期：2026-12-04
- 核验要点：BPF ring buffer 使用 BPF_MAP_TYPE_RINGBUF，reserve/commit/discard 记录；空间不足时 reserve 失败，不阻塞等待。Perf ring buffer 使用 producer-consumer 模型，消费者跟不上时可能丢失样本并报告 PERF_RECORD_LOST。perf_events 还涉及观测权限和数据暴露风险。
- 本项目应用：理解内核事件异步传递、缓冲容量、消费速率和丢失监控；用于诊断方案设计。
- 适用边界：内核观测缓冲区不自动满足控制任务实时性；不能将 tracing/perf/eBPF 的数据无条件视为完整、无扰动或可直接用于安全决策。
