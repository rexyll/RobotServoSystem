# EtherCAT DC故障注入与恢复：官方资料核对摘要

访问日期：2026-12-07

## IgH 1.6
- ecrt_master_state：全局响应从站数、AL状态位集合和链路状态。
- ecrt_slave_config_state：配置从站online/operational/AL状态；状态机更新可能延迟若干周期。
- ecrt_domain_state：用于实时过程数据交换状态监控。
- ecrt_master_sync_monitor_process：DC同步差异上界估计；0xffffffff是错误/无效值。
- activate后不得任意修改slave configuration；阻塞配置和扫描应置于非实时受控生命周期。

## ETG诊断分类
ETG资料举例：0x001A Synchronization error；0x001B Sync manager watchdog；0x002C Fatal SYNC error。具体设备AL码支持及触发条件需查厂商手册和实测。

## 设计结论
1. 无效DC monitor样本进入UNKNOWN/DEGRADED。
2. reference clock变化后必须重建时钟映射。
3. 严重同步/看门狗错误锁存；软异常可去抖。
4. 通信恢复/OP恢复/DC monitor恢复不等于运动可自动恢复。
5. 重新使能需显式授权并重置命令，避免旧轨迹续跑。
6. 应用状态机不能替代认证安全功能。

## 官方链接
- SRC-01-0784 ETG EtherCAT Diagnosis for Users: https://www.ethercat.org/download/documents/ethercat_diagnosis_for_users.pdf
- SRC-01-0785 IgH API Usage: https://docs.etherlab.org/ethercat/1.6/doxygen/apiusage.html
- SRC-01-0786 IgH Master State: https://docs.etherlab.org/ethercat/1.6/doxygen/structec__master__state__t.html
- SRC-01-0787 IgH Slave Config State: https://docs.etherlab.org/ethercat/1.6/doxygen/structec__slave__config__state__t.html
- SRC-01-0788 IgH Application Interface: https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
