# Rockwell Automation：Motion System Tuning应用技术

- 官方资料：https://literature.rockwellautomation.com/idc/groups/literature/documents/at/motion-at005_-en-p.pdf
- 文档：MOTION-AT005E-EN-P，2024年9月版；访问日期：2026-12-05。
- 核心内容：资料覆盖控制环、负载观测器、自适应整定、共振、bump test、自动整定、手动整定和滤波器。其调试方法将系统模型、响应测量、增益计算和滤波器设计结合起来，并强调设备应用条件和受训人员操作。
- 工程映射：将bump test/激励响应作为系统辨识入口；分别检查速度环和位置环，识别共振后再配置滤波器；记录采样率、激励幅值、负载、测试方向、限幅和停止条件。
- 限制：具体驱动器家族和控制平台的参数/步骤不可直接移植到EtherCAT通用驱动器。
- 核验等级：E1（Rockwell Automation官方应用技术文档）。
