# Taskplan-2026-12-13 — 56.300 CLI 共享输出路径双进程竞争验证

## 任务目标

将 56.286 的静态并发审查升级为双独立 CLI 进程的确定性交错测试，验证不同 checkpoint 共享相同输出 basename 时的 last-writer-wins 行为和原子文件完整性。

## 执行内容

- 在 checkpoint 回归测试中增加两个独立 CLI 子进程。
- 两个进程使用不同输入运行定义和不同 checkpoint / lock，指定同一个输出路径。
- 在最终输出 os.replace 调用点增加测试专用跨进程屏障，确保双方均已写好临时 JSON、并已通过最终目标检查。
- 由测试父进程先释放 writer-a，等待其完整退出，再释放 writer-b。
- 断言最终结果字节与 writer-b 的 staged JSON 完全一致；两个 checkpoint 仍分别为 COMPLETED，运行定义摘要不同。
- 增加 CSV 数据、模板、方法说明、Mermaid 时序图及报告。

## 关键结果

- 输出路径没有跨 checkpoint 全局互斥；两个不同 checkpoint 的进程均可成功发布到同一 basename。
- 后发布者完整替换先发布者结果，不发生 JSON 字节交错。
- 先发布者 checkpoint 仍然 COMPLETED，但结果文件在共享 basename 下已不可见。
- 需要保留历史结果时，应使用每次运行独立输出路径；共享路径仅适合明确接受 last-writer-wins 的场景。

## 验证状态

- 修复子进程统一回收逻辑后，回归测试通过 Linux 与 macOS 正式 checkpoint/CLI suite：两平台均 111 tests 全部通过（Linux 91.381s；macOS 45.277s，3 项平台条件 skip）。
- [Checkpoint POSIX dir_fd prototype Run 49084711364](https://github.com/rexyll/RobotServoSystem/actions/runs/49084711364)：completed / success，Linux、macOS POSIX 与 Windows 2022/latest 四个 jobs 全部成功。
- 测试实现提交：8553fc02b9d33208f4c32c6a276db6d153e92fa0。
- 未修改生产逻辑、CLI 契约、checkpoint schema v2、lock metadata v1 或 durability policy。

## 不变项

- 仓库：rexyll/RobotServoSystem。
- 分支：main。
- V1.0 冻结基线：23 个一级章节 / 269 个二级任务。
- 根 Taskplan.md 原始整体计划不修改。
