# CiA CAN CC/FD与CANopen摘要

- 官方资料：https://www.can-cia.org/can-knowledge/；https://www.can-cia.org/can-knowledge/canopen/；https://www.can-cia.org/can-knowledge/standardized-higher-layer-protocols
- 来源编号：SRC-01-0468至0470；访问日期：2026-12-05。

## 分层区分

CAN CC和CAN FD属于CAN数据链路技术；CANopen CC和CANopen FD是建立在相应CAN代际之上的上层通信系统。不能将CAN FD物理接口等同于CANopen FD协议支持。

## 能力概览

CiA资料列出经典CAN数据字段最多8字节、CAN FD最多64字节；常见高速CAN CC可达1 Mbit/s，CAN FD数据阶段可达更高速率，实际受控制器、收发器、线长、拓扑和位时序约束。

## CANopen

CANopen使用对象字典和标准化通信对象，包含周期过程数据、参数访问和网络管理等功能。CANopen CC历史上面向嵌入式及运动控制应用；CANopen FD提供更大数据承载能力。产品支持和一致性仍需逐型号确认。