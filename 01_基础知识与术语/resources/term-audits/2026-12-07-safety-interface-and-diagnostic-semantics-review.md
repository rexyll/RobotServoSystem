# 56.146 安全接口链路和诊断语义术语审查

日期：2026-12-07

| 术语 | 本专题使用口径 | 防止混淆 |
|---|---|---|
| OSSD | Output Signal Switching Device，安全传感器的开关型输出信号/输出对 | 不等同普通PNP输出；需匹配测试脉冲、短路/交叉监测及下游安全输入 |
| EDM（external device monitoring） | 保护设备对下游接触器等外部执行元件反馈的监视功能 | 不等同驱动器端名称相同的EDM反馈输出 |
| Drive EDM feedback | 特定驱动器提供的STO输入/安全回路状态反馈信号（按型号手册） | 不得假设其直接检查机械制动器、接触器触点或实际机械静止 |
| FSoE | FailSafe over EtherCAT，EtherCAT上的安全通信层；基于CPF 12及ETG.5100 | 不是普通EtherCAT PDO或普通网络变量 |
| Black Channel | 普通传输系统不承担安全数据完整性保障，由安全端点协议处理安全校验 | 不代表可忽略链路时延、丢帧、Watchdog或端点实现 |
| Connection ID | FSoE连接身份参数 | 必须唯一并与配置绑定；与EtherCAT从站地址/普通节点ID不能混为一谈 |
| FSoE Watchdog | 监视安全帧是否在允许时间内有效到达的连接时限 | 不等同普通EtherCAT周期，也不能直接当作整机停止时间 |
| ComError | 特定安全连接实现报告的通信错误状态 | 错误码和组状态依Safety PLC产品，不得跨品牌复用 |
| Safety group state | Safety PLC逻辑组运行、停止、错误、复位等状态 | 不等同于整机机械停止/保持或所有驱动轴安全状态 |
| Safety project checksum | 安全逻辑/参数/映射等项目配置身份的校验信息 | 校验值匹配不替代功能验证、配置审批或证书范围确认 |
| Standard status mirror | 由安全控制器向普通控制器暴露的只读状态副本 | 不能作为唯一安全停止输入或解除安全锁存的信号 |

## 治理结论

- OSSD、EDM、FSoE、Watchdog、Connection ID、Safety group等概念在全局词表已有相关条目；本专题只明确产品接口与信号语义，避免重复新增RBS-TERM ID。
- 同一缩写跨品牌/模块必须以信号方向、信号额定值、诊断目标、端子和具体手册定义，不按缩写自动映射。
- 设备级状态、通信连接状态、驱动安全状态和机械/机器人状态分开记录。
