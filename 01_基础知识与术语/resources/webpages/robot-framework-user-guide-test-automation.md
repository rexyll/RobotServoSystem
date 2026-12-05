# Robot Framework User Guide：关键字驱动的测试编排

- 官方资料：https://robotframework.org/robotframework/latest/RobotFrameworkUserGuide.html
- 项目主页：https://robotframework.org/
- 对应来源：SRC-01-0431
- 访问日期：2026-12-05
- 核心内容：Robot Framework 是可扩展、关键字驱动的自动化框架；测试数据与执行引擎分离，通过库连接被测对象，支持层级测试套件、setup/teardown、标签、XML 输出和 HTML 日志/报告。
- 伺服系统应用：可将“启动仿真—加载轴配置—建立总线—检查从站状态—下发受控命令—采集反馈—清理现场”封装为可复用关键字，供系统级验收和跨团队协作。
- 工程注意：关键字应表达可观察动作和判据，避免把复杂控制算法藏进测试 DSL；测试失败后的 teardown 应确保撤销使能、停止仿真、关闭进程并保存诊断数据。
- 限制：框架本身不提供 EtherCAT/CAN 驱动或实时控制能力；HTML 报告不等于完整原始证据；RPA 能力与机器人伺服测试不是同一概念。