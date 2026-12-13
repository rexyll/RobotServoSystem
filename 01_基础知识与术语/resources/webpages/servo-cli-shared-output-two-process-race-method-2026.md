# CLI 共享输出路径双进程竞争验证方法（56.300）

## 目的

用两个真正独立的 CLI 子进程验证：当它们持有不同 checkpoint 锁、但共同使用一个输出路径时，当前 POSIX 原子输出发布是否提供跨运行互斥，还是允许 last-writer-wins。

## 测试配置

- 两个独立输入定义，使用不同的顶层 case_id 和 random_seeds。
- 两个独立 checkpoint 文件及对应 sidecar lock。
- 一个共同的输出 JSON 路径；开始时目标 basename 不存在。
- 每个子进程单独运行 precision CLI，不共享 Python 进程内状态。
- 测试 launcher 仅在最终结果临时文件对共同输出 basename 执行 dirfd-relative os.replace 时安装屏障；checkpoint 的 replace 不受拦截。

## 可控交错步骤

1. 两个进程独立完成计算，构造各自完整结果 JSON，并将其写入各自唯一的输出临时文件。
2. 两个进程都进入 os.replace 包装器；此时它们已经通过生产代码中的最终目标 stat 检查。屏障复制临时文件字节以供比较，并通知测试协调者。
3. 协调者确认两个进程均已到达屏障，且目标 basename 尚不存在。
4. 先释放 writer-a。等待其 CLI 完整退出后，验证共同输出字节与 writer-a 的 staged JSON 完全相同。
5. 再释放 writer-b。等待其 CLI 完整退出后，验证共同输出字节与 writer-b 的 staged JSON 完全相同，且不再等于 writer-a 的 staged JSON。
6. 验证两个 checkpoint 均为 COMPLETED，两个运行定义摘要不同，两个 staged 结果记录各自的 checkpoint 路径，两个 CLI 返回码均为 0。

## 解释

该测试将两个最终目标检查安排在任何一次 replace 之前，再以明确顺序提交两个完整临时文件。它验证的是：当前实现没有输出路径级 compare-and-swap 或全局 writer lock；两个不同 checkpoint 的运行均可成功，第二个 replace 会完整覆盖第一个结果。

原子 replace 仍提供单文件完整性：最终 basename 内容应与其中一个完整 staged JSON 字节序列一致，而不是两个结果的字节混合。测试同时证明“结果可追溯到各自 checkpoint”不等于“结果路径有互斥或保留历史能力”。

## 覆盖边界

- 只验证 POSIX dirfd-relative 输出路径和本地临时目录。
- 使用测试 launcher 的受控屏障确定 replace 顺序；不是随机压力测试，也不代表所有文件系统实现。
- 不覆盖 Windows 路径式输出实现、NFS/SMB、分布式文件系统、真实断电或硬件缓存行为。
- 单次确定性交错证明了允许的竞态；不用于估计发生概率或性能。
- 本测试不要求新增 output lock、拒绝覆盖选项、run ID 或输出 schema 字段。

## 消费者约束

不同运行必须保留结果时，应给每个运行分配不同的规范化输出路径或独立 run 目录。不要将共享输出路径当作运行注册表；不要依靠“两个 CLI 都返回 0”推断两份结果均仍然可从同一路径读取。共享 basename 只保留最后成功 replace 的结果。
