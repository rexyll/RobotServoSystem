# IgH EtherCAT Master 1.6 PDO、Domain与SDO API摘要

- 官方来源：https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html

## 核对要点
- ecrt_slave_config_pdos()用于指定完整PDO配置；其配置应在主站激活前完成。
- ecrt_slave_config_reg_pdo_entry()按对象索引/子索引注册PDO entry，返回过程映像偏移，可选输出bit position；非字节对齐时需要处理位偏移。
- ecrt_slave_config_reg_pdo_entry_pos()按Sync Manager、PDO位置和entry位置注册，适用于PDO entry索引不唯一的情况。
- Domain过程映像通过ecrt_domain_data()访问；ecrt_domain_process()处理Domain datagram状态，ecrt_domain_queue()将其加入发送队列。
- ecrt_slave_config_sdo()用于添加配置阶段SDO写入；PDO assignment/mapping应使用PDO配置API，而不是作为普通SDO配置重复配置。
- API文档区分master_idle/blocking与master_op/rt_safe等使用上下文。

## 使用边界
具体API签名、返回值和实时上下文以IgH 1.6文档为准。此摘要不替代版本化API文档。
