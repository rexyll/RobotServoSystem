# Beckhoff AX5000：EtherCAT 同步、周期与任务优先级

- 同步页面：https://infosys.beckhoff.com/content/1033/ax5000_usermanual/13129566731.html
- 驱动总线页面：https://infosys.beckhoff.com/content/1033/ax5000_usermanual/13129630859.html
- 访问日期：2026-12-04

Beckhoff 文档用 NC/PLC 任务周期、任务优先级、Sync1 和同步映射案例说明：即使从站有固定同步消费时刻，主站任务调度也可能使 PDO 帧迟到，从而触发驱动器同步错误。资料也区分 cycle time、synchronicity 和 simultaneity。案例针对 AX5000/TwinCAT，不能无条件推广到所有主站/驱动器。
