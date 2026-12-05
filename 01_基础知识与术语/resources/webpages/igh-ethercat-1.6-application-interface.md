# IgH EtherCAT Master 1.6 Application Interface 摘要

- 官方文档：https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
- 来源编号：SRC-01-0464；访问日期：2026-12-05。

## 核心对象

- Master：主站实例及其总线管理对象。
- Domain：周期过程数据的逻辑组织和交换单元；至少需要一个Domain承载过程数据。
- Slave configuration：按alias、position、vendor ID和product code取得的从站配置对象。
- PDO registration：按对象字典索引/子索引注册PDO条目，并获得Domain过程映像偏移；可选返回位偏移。

## 生命周期与关键调用

配置期创建Domain、获取从站配置、配置PDO和DC并完成注册；调用activate后进入运行阶段。激活后应用负责周期性调用master receive/send，并按API要求处理Domain。Domain queue将过程数据Datagram排入后续发送队列；Domain process评估收到的Datagram/WKC状态；Domain state读取过程数据交换状态。master state读取全局主站状态，slave config state读取配置从站状态。

## 实时边界

文档将多个函数标记为master_idle/blocking或master_op/rt_safe。创建Domain、获取从站配置、PDO注册、激活和停用等操作属于配置/生命周期管理，不应放进严格实时周期。Domain数据访问、周期收发和状态读取等接口按具体标记在激活后使用。

## 注意

API行为与版本绑定。不要把IgH接口名称直接套用到其他主站；不要仅凭send成功推断从站已收到有效数据；不要在deactivate后继续使用被释放的配置对象指针。
