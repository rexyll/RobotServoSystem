# 多轴数据一致性与实时数据新鲜度：公开资料摘要

访问日期：2026-12-06。本文仅记录官方公开资料的相关技术范围，不复制受版权保护的标准全文。

## SRC-01-0737 — EtherCAT Technology Group, EtherCAT Technology / Distributed Clocks
URL: https://www.ethercat.org/en/technology.html
ETG说明分布式时钟用于多个分布式过程/伺服轴的高精度同步，并通过硬件时钟校准与传播延迟补偿降低节点间同步误差。该资料支持“DC用于分布式时钟同步”的结论；不支持将DC等同于应用层快照原子性、主站实时调度保证或端到端数据年龄保证。
核验等级：E1（协议组织官方技术说明）。

## SRC-01-0738 — EtherCAT Technology Group, ETG.2200 EtherCAT Implementation Guide V3.2.3
URL: https://www.ethercat.org/download/documents/ETG2200_V3i2i3_G_R_EtherCATImplementationGuide.pdf
第4.4.7节描述SubDevice与MainDevice同步方式，包括FreeRun、与帧接收/SM事件同步及DC SYNC0/SYNC1事件同步。不同方式的触发机制和抖动来源不同。应用实现仍需核查设备ESI、SyncManager配置、最小周期时间和实际数据锁存时刻。
核验等级：E1（ETG官方实施指南公开版；仅据公开可访问页面/章节摘要，不宣称全文逐条审查）。

## SRC-01-0739 — ros2_control, Controller Manager documentation
URL: https://control.ros.org/master/doc/ros2_control/controller_manager/doc/userdoc.html
官方文档描述控制管理器实时循环执行硬件read、controller update和硬件write；提供周期/执行时间统计、overrun处理参数，并说明实时线程调度注意事项。该框架的参数和实现随ROS 2发行版演进，工程引用必须锁定具体发行版/commit。
核验等级：E1（项目官方文档，Rolling/master页面）。

## SRC-01-0740 — ros2_control, Different Clocks used by Controller Manager
URL: https://control.ros.org/lyrical/doc/ros2_control/controller_manager/doc/clocks.html
文档区分非仿真环境中实时read/write循环使用的RCL_STEADY_TIME与controller update接口使用的RCL_ROS_TIME，并说明仿真时钟行为不同；steady time用于避免系统时间调整影响实时循环。项目应按实际发行版核验此行为，不能把框架具体实现推广成所有实时系统通则。
核验等级：E1（项目官方文档，Lyrical页面）。

## SRC-01-0741 — EtherCAT Technology Group, EtherCAT Device Protocol Poster
URL: https://www.ethercat.org/download/documents/EtherCAT_Device_Protocol_Poster.pdf
概述DC System Time、参考时钟、偏移/传播延迟/漂移校正以及SM与SYNC事件的应用同步关系；适合作为DC机制概览。详细实现应以对应ETG规范版本和设备实现手册为准。
核验等级：E1（协议组织官方公开海报）。

## 适用边界

上述资料分别支持EtherCAT设备时钟/应用事件同步和ros2_control实时循环时钟/overrun行为。Age、Skew、原子快照代次、命令有效期及降级规则属于本知识库的工程定义与推导，必须由目标控制架构、设备手册和验证结果进一步确认。
