# IgH EtherCAT Master 1.6：PDO、Domain与SDO配置API边界

> 核验日期：2026-12-06。接口以IgH EtherCAT Master 1.6文档为准，其他主站/版本不可直接套用。

## 官方来源

- EtherCAT Application Interface 1.6：  
  https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
- Notes regarding API Usage：  
  https://docs.etherlab.org/ethercat/1.6/doxygen/apiusage.html

## PDO / SyncManager配置

- `ecrt_slave_config_pdos()`用于指定完整PDO配置，是配置SyncManager、PDO Assignment和PDO Mapping等函数的便捷封装。
- `ecrt_slave_config_reg_pdo_entry()`按对象Index/Sub-index注册PDO entry，返回其在Domain process data中的偏移；可选返回bit position。
- `ecrt_slave_config_reg_pdo_entry_pos()`按SM index、PDO位置和entry位置注册，适用于PDO entry Index不唯一的情况。
- PDO配置/注册须在`ecrt_master_activate()`前、非实时配置上下文完成。
- Domain process image在主站激活后形成；实时周期中通过Domain数据指针及queue/process等接口交换过程数据。

## SDO配置

- `ecrt_slave_config_sdo()`为从站配置对象添加普通SDO配置值；主站配置从站时将其下载到设备。
- SDO配置通常在主站激活时执行；特定重配置/从站电源故障恢复场景可能再次执行。
- API为配置阶段/阻塞接口，须按IgH文档规定在非实时上下文、主站激活前调用。
- 通用SDO API不自动完成端序转换；应按数据类型选择8/16/32位包装函数或自行正确编码。

## 关键禁止混用点

IgH 1.6 API文档明确指出：
- PDO Assignment对象范围0x1C10–0x1C2F；
- PDO Mapping对象范围0x1600–0x17FF及0x1A00–0x1BFF；
- 不应通过`ecrt_slave_config_sdo()`将这些对象作为普通SDO配置重复写入；
- 应通过`ecrt_slave_config_pdos()`及其相关PDO配置函数完成PDO/SM配置。

这是一条IgH主站API使用规则，不是要求所有EtherCAT主站都采用相同软件调用方式；具体主站工程仍须遵循对应API文档。
