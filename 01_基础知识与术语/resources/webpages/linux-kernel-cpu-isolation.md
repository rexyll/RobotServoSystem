# Linux CPU Isolation 与实时噪声控制

- 来源：Linux kernel documentation, “CPU Isolation”
- URL：https://docs.kernel.org/admin-guide/cpu-isolation.html
- 获取日期：2026-12-04
- 关键内容：IRQ affinity、isolcpus、nohz_full、housekeeping CPU、mlock、SMT、CPU frequency、深度 C-state 与固件 SMI 等因素会影响隔离 CPU 的噪声。
- 工程解释：CPU 隔离需要同时规划 IRQ、housekeeping、RCU 和实时线程；只设置线程 affinity 或 isolcpus 不足以证明 CPU 无干扰。
- 适用边界：Linux 平台调优指南；具体参数必须在目标硬件上验证，不能直接复制到不同 CPU/NIC/内核。
- 关联来源：SRC-01-0179。
