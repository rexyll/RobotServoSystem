# 机器人动态SSM、SPE和安全速度监控：官方标准与产品资料摘要（56.144）

访问/核验日期：2026-12-07。仅记录官方URL、版次、适用范围和短摘要，不复制标准/手册全文。

## 沿用 SRC-01-0797 — ISO 10218-2:2025

官方页面：https://www.iso.org/standard/73934.html  
公开预览索引：https://gso-sims-preview-doc-aws.s3-eu-west-1.amazonaws.com/iso-10218-2-2025-en.html

- Edition 2，2025-02发布。
- 第5.14.5为Speed and separation monitoring（SSM）；Annex L为规范性SSM分离距离附件。
- 3.1.9.10定义机器人应用任一移动危险部件与任何操作者之间的最短允许分离距离，该值可以固定或可变。
- 3.1.8.5将monitored-speed定义为把速度限制在配置值内的安全功能；第5.5.6列出速度限制监控。
- 正式项目应核对受控全文第5.14.5、第5.5.6和Annex L具体条款/公式；公开预览术语信息不取代标准全文。

## 沿用 SRC-01-0814 — ISO 13855:2024

官方页面：https://www.iso.org/standard/80590.html

- Edition 3，2024-11发布；依据人体接近方向和防护设备类型定位/确定防护装置尺寸。
- 公开摘要指出跑、跳、跌倒等接近方式不在其考虑接近方式范围内。
- 应与ISO 10218-2:2025及IEC 62046:2026联合核对适用性；该标准不替代机器人停止性能验证或人员跟踪安全能力验证。

## 新增 SRC-01-0820 — IEC 62046:2026

官方页面：https://webstore.iec.ch/en/publication/68393

- Edition 2，2026-07-28发布，取代IEC 62046:2018。
- 标准范围为敏感保护设备SPE的选择、定位、配置与调试，覆盖IEC 61496系列ESPE和ISO 13856-1压力敏感垫/地板。
- 本版重大变更包括文档重组，新增vision/radar系统信息，更新muting，增加whole-body access，更好对齐ISO 13855。
- IEC页面说明该标准与ISO 13855配合使用。
- 不应把普通摄像头/雷达输出的人员坐标视作安全相关检测；设备适用性必须检查故障行为、环境/遮挡限制、响应时间、检测能力和功能安全边界。

## 沿用 SRC-01-0790 — IEC 61800-5-2:2016+AMD1:2026 CSV

官方页面：https://webstore.iec.ch/en/publication/117563

- Edition 2.1，2026-10-30发布；驱动安全相关PDS(SR)设计、集成和验证的产品标准。
- 驱动器安全速度监控/停止子功能的实际能力须以具体型号、HW/FW、证书、安全手册和参数化方法确定。
- 不能将IEC 61800-5-2驱动器子系统合规等同于机器人应用SSM整体合规；它不替代整机风险分析和人员检测。

## 新增 SRC-01-0821 — SICK sBot Speed Operating Instructions

官方PDF：https://cdn.sick.com/media/docs/7/57/957/operating_instructions_safe_robotics_area_protection_sbot_speed_en_im0077957.pdf

- 文档号8022412/1LE5/2023-10-12；产品sBot Speed，系统含安全激光扫描器和Flexi Soft安全控制器。
- 手册描述警告场触发普通降速请求，随后在配置延迟后激活安全监控低速，并切换到更小保护场；实际速度尚未达到低速边界时不应缩小保护场。延迟仅是该SICK方案产品配置项，不是行业固定值。
- 退出时要求观察保护场和警告场的特定清除序列；如序列不满足，阻止自动重启。
- 提供S300 Mini Remote、microScan3 Core等具体扫描器响应时间组成示例（扫描周期、多次采样、EFI/输出处理等）。这些值/公式只对手册列出的SKU和设置有效。
- 安全监控速度要求由对应机器人控制器安全功能实现；手册示例提及的PL/类别不应外推为其他产品/项目指标。

## 新增 SRC-01-0822 — ABB Functional safety and SafeMove for OmniCore, Application manual

官方PDF：https://library.e.abb.com/public/e8370b4f5de84f6888513fc4d637ea15/3HAC066559%20AM%20Functional%20safety%20and%20SafeMove%20for%20OmniCore-en.pdf

- Document ID 3HAC066559-001，Revision U；适用SafeMove Standard/Standard+/Premium/Premium+及RobotWare 7.20；追溯页Checked in 2025-11-05。
- SSM工具用于计算停止距离/时间并配置激光扫描器逻辑；配置前要建立机械臂与工具碰撞几何、安全区、简单运动路径，再将安全配置写入控制器并录制仿真。
- 配置输入包括真实操作员接近速度、有效载荷、降速/最高机器人速度和扫描器属性；反射表面测量误差需要增加保护距离。
- Tool Speed Supervision可监控TCP、肘部和工具速度监控点；关节运动/工具旋转时肘部/工具点速度可能高于程序TCP速度。
- 产品实现和参数不能移植到其他品牌或未验证的硬件/固件配置。

## 工程结论

1. 动态SSM必须在真实安全时间预算内使用时标一致的数据，不得用平均采样周期代替最坏数据年龄。
2. 运动控制器降速请求与安全相关实际速度监控必须独立定义；低速未确认前，不得提前切换更小保护场。
3. 多人员、目标丢失、遮挡、超出跟踪人数和测量/通信故障必须进入经SRS定义的保守响应。
4. 速度上限查表/在线解算必须绑定姿态、载荷、工具/工件、方向、外部轴及实测停止性能；不能在未经验证的状态外推更高速度。
5. 安全重启条件/自动重启必须单独做风险评估，复位与启动分离。
