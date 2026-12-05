# ROS 2 Managed Nodes — 生命周期设计摘要

- 原始资料：https://design.ros2.org/articles/node_lifecycle.html
- 来源ID：SRC-01-0512；访问日期：2026-12-05。
- 文档标注2015-06撰写、2021-02最后修改。
- 核心内容：managed node主状态包括Unconfigured、Inactive、Active、Finalized，并定义configure、cleanup、activate、deactivate、shutdown、destroy等转换及转换阶段回调。
- 伺服应用：把硬件资源配置与激活分离，由外部监督者协调组件启动、监控和恢复。
- 边界：ROS节点Active不代表EtherCAT OP、CiA 402 Operation Enabled或机器人安全运动许可。
- 归档说明：本地研究摘要和原始链接，不复制设计文档全文。
