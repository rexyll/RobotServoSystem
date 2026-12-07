# 56.148 安全软件生命周期与配置/变更管理术语审查

日期：2026-12-07

| 术语 | 本专题使用口径 | 防止混淆 |
|---|---|---|
| Safety lifecycle | 安全相关系统/软件从计划、需求、设计、实现、验证、确认、运行、维护到修改/退役的受控活动 | 不是只指开发阶段或一次投产测试 |
| Configuration baseline | 经批准、可唯一识别的硬件/固件/工具链/程序/参数/映射/应用几何和证据集合 | 不等同一份工程文件或单个 CRC |
| Safety program signature | 特定厂商安全程序/工程数据的签名标识 | 只覆盖厂商定义的数据，不一定包含安全硬件、工具、映射外项目或实体接线 |
| Checksum / CRC | 用于检测特定数据集/传输/保存状态一致性的校验标识 | 相等不证明逻辑正确、功能已测试、证书有效或现场接线正确 |
| Software tool qualification / confidence | 对开发、配置、编译、测试、验证工具的适用性与限制进行评估 | 不因工具名称或厂商宣传自动获得 |
| Impact analysis | 评估变更影响到的危险、SRS、安全功能、设备、共享依赖、测试和证据 | 不能只看源码差异；未改组件也可能受影响 |
| Regression testing | 对变更功能及受影响/未受影响区域关系做有论据的再测试 | 不意味着所有变更都只测一小块，也不能无理由省略完整测试 |
| Periodic test / proof test | 按适用标准、设备手册和批准计划周期执行的功能/诊断验证 | 不存在可普遍套用的统一周期，不能以状态灯替代 |
| Firmware package authenticity | 供应商批准来源及数字签名/完整性验证的包身份 | SHA-256 记录不自动证明发布者身份或证书范围 |
| Compatibility matrix | 供应商支持的具体硬件、固件、工具、库和证书组合 | 同系列/同型号名称不代表版本互相兼容 |
| Rollback / recovery | 经批准且供应商支持的恢复到已知基线过程 | 回退不自动证明安全状态恢复，也不自动关闭变更调查 |
| Validated / locked | ABB SafeMove 特定配置生命周期状态，指通过相应验证并受控锁定 | 不跨品牌泛化为通用 Safety PLC 状态 |

## 治理结论

- 复用既有 SRS、configuration management、verification、validation、proof test、PL/SIL、checksum、FSoE 等词项，不新增重复 RBS-TERM ID。
- “CRC/signature 匹配”“包 SHA-256 正确”“在线/离线版本一致”“功能测试通过”“安全配置已批准”必须分别记录，不能互相代替。
- 周期、回退、升级窗口、兼容性和产品认证适用范围均须引用具体厂商文档及批准记录。
