# Beckhoff CoE PDO Assignment资料摘要

- 官方来源：https://infosys.beckhoff.com/content/1033/el252x/1858080267.html

## 核对要点
- 设备示例展示Sync Manager与PDO Assignment之间的关系。
- 常见对象包括1C12h RxPDO Assignment、1C13h TxPDO Assignment，以及1600h系列和1A00h系列PDO映射对象。
- Sync Manager 2/3常用于过程数据方向，但具体分配随设备设计而异。
- PDO映射内容、数据长度和可选PDO均需以具体产品页面和ESI为准。

## 使用边界
Beckhoff产品示例用于说明CoE对象关系，不应把某一端子默认映射直接套用到其他驱动器或厂商设备。
