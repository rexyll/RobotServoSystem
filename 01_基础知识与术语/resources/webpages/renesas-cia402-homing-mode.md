# Renesas EtherCAT CiA 402 Homing Mode — 资料摘要

- 原始资料：https://www.renesas.com/en/document/apn/rzt2n-group-4-axis-motor-control-sample-program-startup-manualethercat-cia402
- 来源ID：SRC-01-0516；R01AN8308EJ0100 Rev.1.00，2026-11-04。
- 内容要点：样例Homing Mode使用0x6060模式选择、0x607C Home Offset、0x6098 Homing Method、0x6099 Homing Speed和0x609A Homing Acceleration，并展示PDO映射和单位换算。
- 工程应用：核验对象、单位和过程映像映射，防止直接照搬示例换算。
- 适用边界：只说明Renesas该四轴示例实现，不代表所有CiA 402驱动器都实现相同方法或PDO。
