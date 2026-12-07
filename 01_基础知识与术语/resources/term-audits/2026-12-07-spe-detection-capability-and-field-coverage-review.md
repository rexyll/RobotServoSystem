# 56.145 SPE检测能力与保护场覆盖术语审查

日期：2026-12-07

| 术语 | 使用口径 | 防止混淆 |
|---|---|---|
| SPE | Sensitive Protective Equipment，敏感保护设备 | 与普通监控传感器、非安全相关视觉/雷达输出区分 |
| ESPE | Electro-Sensitive Protective Equipment，电敏保护设备 | 是具体保护设备类别，不等于所有人员存在检测产品 |
| AOPD | Active Opto-electronic Protective Device，主动光电保护装置 | 按IEC 61496-2适用范围和确切产品声明识别 |
| AOPDDR | Active Opto-electronic Protective Device responsive to Diffuse Reflection，主动光电漫反射保护装置 | 按IEC 61496-3具体版本/类型核对，不能把普通LiDAR等同 |
| RPD | Radar Protective Device，雷达保护设备 | 需核对IEC TS 61496-5适用技术/目标/环境边界；普通雷达不自动具有安全保护属性 |
| VBPD | Vision-Based Protective Device，视觉型保护设备 | 必须对应专用技术路线和产品证据，不等于普通AI相机 |
| Protective field | 保护场 | 必须绑定实际设备配置、安装基线和现场几何 |
| Detection capability | 检测能力 | 不等同于应用覆盖完整性；不同目标尺寸/材料/姿态可能影响检测 |
| Occlusion / shadow zone | 遮挡/阴影区域 | 不能依据软件场区预览推断障碍物后方可被检测 |
| Field coverage validation | 保护场覆盖验证 | 需覆盖真实接近/伸入路径与现场配置，而非只确认设备在线 |
| Revalidation | 再验证 | 变更后根据影响分析确认需要重测的场区、安全输出和机器人响应 |
| Configuration identity | 配置身份 | 通过设备/固件/参数文件与SHA-256/版本记录绑定，不仅靠截图或人工描述 |
| Test object | 测试物 | 按标准和产品说明书要求选择尺寸/材料/几何，不自创替代测试物 |

## 治理结论

- 全局术语表已存在SPE、ESPE、保护场、AOPD/AOPDDR相关概念；本专题只细化使用范围，不新增RBS-TERM ID。
- RPD、VBPD在本专题按其标准专用含义使用；如后续全局术语去重发现缺项，应先检查同义词/别名，再决定是否新增。
- IEC技术规范、产品手册和证书声明必须与确切传感器型号、硬件/固件、安装条件及适用场景关联。
- 保护场覆盖通过不代表系统PL/SIL或SSM整体符合性；仍需完整风险评估、安全需求规格和验证/确认。
