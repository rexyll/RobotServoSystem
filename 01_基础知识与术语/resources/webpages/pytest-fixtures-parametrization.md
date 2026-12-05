# pytest Fixtures 与参数化测试

- 官方资料：https://docs.pytest.org/en/stable/how-to/fixtures.html
- 参数化资料：https://docs.pytest.org/en/stable/how-to/parametrize.html
- 对应来源：SRC-01-0430
- 访问日期：2026-12-05
- 核心内容：pytest fixture 以依赖声明组织测试准备与资源，支持不同作用域和复用；parametrize 可按多个输入集合重复执行测试，pytest 还提供测试标记和插件扩展。
- 伺服系统应用：用 fixture 管理仿真进程、配置文件、测试数据、虚拟总线节点、日志目录和台架会话；参数化覆盖驱动器型号、轴数、采样周期、PDO 映射、CiA 402 状态和故障条件。
- 工程注意：fixture teardown 必须在失败/中断时尽力清理；硬件资源 fixture 应实现独占锁、超时和状态检查；参数化矩阵需控制组合爆炸并记录被筛除的组合依据。
- 限制：fixture 生命周期和测试进程生命周期不等于物理设备安全状态；pytest 本身不提供实时性保证，也不能替代目标平台测试。