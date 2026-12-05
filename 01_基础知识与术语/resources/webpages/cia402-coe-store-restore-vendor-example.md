# CiA 402 / CoE 参数存储与恢复：厂商实现示例

- 官方资料：https://doku.amk-motion.com/en/Subsystems/PDK_206016_DS402_Standard_en/Content/Resources/PDF-Dateien/PDK_206016_DS402_Standard_en_.pdf
- 版本：AMKmotion PDK 206016 DS402 Standard，文档版本2023/27；访问日期：2026-12-05。
- 核心内容：该厂商手册说明其CoE驱动器将参数映射为index/sub-index；0x2000起包含厂商专用参数；参数修改默认暂存于RAM，需通过0x1010 Store parameters写入非易失存储；0x1011执行恢复默认参数。手册明确该行为属于AMK产品实现。
- 伺服系统映射：参数工具应将在线临时值与非易失保存动作分开管理，显示“已写入RAM”“已保存到非易失存储”“已重启并回读确认”等状态；在下发前核验具体驱动器固件和对象字典。
- 边界：0x1010/0x1011的支持范围、子索引、触发值和执行条件依设备实现，不能仅凭CiA 402或CoE名称假设所有厂商一致。必须查目标产品手册/ESI/对象字典，不得盲写。
- 核验等级：E1（AMKmotion官方产品手册）。
