# EtherCAT DC与同步事件资料摘要

- ETG Technology: https://www.ethercat.org/en/technology.html
- ETG.2200 Implementation Guide: https://www.ethercat.org/download/documents/ETG2200_V3i2i3_G_R_EtherCATImplementationGuide.pdf
- ETG Device Protocol Poster: https://www.ethercat.org/download/documents/EtherCAT_Device_Protocol_Poster.pdf

## 核对要点
- ETG区分FreeRun、基于帧接收/SM事件同步和DC SYNC0/SYNC1同步。
- DC通过参考时钟、传播延迟测量/补偿和漂移补偿使从站时钟共享时间基准。
- DC本地时钟可触发同步输出、输入采样时间戳和从站应用中断。
- 网络节点时钟同步不等于驱动器内部采样、控制环和PWM更新均已同步；这些取决于设备实现。

## 使用边界
ETG技术页面的亚微秒级能力描述不是任意设备组合的整机保证。本摘要为官方资料要点，不是规范副本。
