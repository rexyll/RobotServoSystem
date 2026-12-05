# PROFINET RT/IRT/TSN选型摘要

- 官方资料：https://www.profibus.com/fileadmin/media/downloadsection/installation_guide/PROFINET_Design_Guideline_8062_V159_Jan25.pdf
- 来源编号：SRC-01-0471；访问日期：2026-12-05。

## 实时通道

PROFINET设计指南区分NRT、RT、IRT和TSN。RT适用于一般实时通信；IRT提供等时实时能力；TSN通道依赖相应时间敏感网络机制。CC-C支持IRT，CC-D支持TSN；设计指南指出CC-C与CC-D不能在同一功能组中混合。

## 同步条件

时钟同步是可选功能，设备必须明确支持相应时钟同步能力。需要检查GSD文件、设备数据表、控制器、交换基础设施、时钟域和工程工具配置。

## 运动控制

PROFIdrive应用类别用于定义驱动器接口和运动控制应用。多轴中央运动控制需核对时钟同步、驱动器应用类别和全链路周期配置。