# 2026-12-07 56.133 时钟映射与低32位展开审查

## 重点审查结论
1. IgH 1.6 API reference_clock_time返回低32位且已减去reference clock transmission delay；不能将其误读为完整64位时间戳或零延迟硬件cross timestamp。
2. 低32位ns回绕周期为4.294967296秒，半周期为2.147483648秒。使用模差展开要求样本间隔/可能时间增量小于半周期且时钟连续；更长间隔应标记ambiguous并重新采样/校准。
3. IgH API描述reference clock时间由sync_slave_clocks datagram读取；读取接口必须与datagram完成生命周期正确关联，不能在未收到新datagram时重复使用旧数据。
4. 用户态mono_before/mono_after区间中点只能给出估计样本时刻；区间宽度不包括所有EtherCAT传输、排队和驱动内部不确定度。
5. 应使用中心化仿射回归估计频率比例和offset，不能直接对大绝对ns值进行普通double回归。
6. 时间权威必须单向明确：Linux应用时间驱动DC，或DC作为事件时间域供Linux映射；不能形成未分析的双servo反馈环。
7. PTP_SYS_OFFSET_EXTENDED的clockid语义依内核UAPI版本；Linux 6.12以后才可按新定义使用首个reserved字段指定CLOCK_MONOTONIC，旧内核不能盲用。
8. PHC/PTP与EtherCAT DC是独立同步体系；ptp4l/phc2sys不自动同步DC。

## 目标设备待核验
- Linux内核版本、PTP UAPI、clocksource、NIC PHC能力及硬件时间戳支持；
- IgH版本/补丁、reference clock identity、同步datagram的真实采样和接收时序；
- DC低32位样本频率、最大采样间隔、传输/处理延迟；
- 时钟漂移、温度依赖、主站/从站重启行为；
- 项目允许的映射误差、holdover期限和重校准策略。

## 验证边界
仅完成官方文档研究、算法/测试设计和模板归档；无目标硬件实测、PHC cross timestamp、DC长期漂移测试或HIL验证。
