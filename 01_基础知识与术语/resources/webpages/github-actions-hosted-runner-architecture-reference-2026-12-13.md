# GitHub Actions 托管 Runner 架构参考

- 检索日期：2026-12-13
- 官方文档：[GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
- 官方文档：[Choosing the runner for a job](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job)

## 本任务使用的 runner labels
| Architecture / platform | Label |
|---|---|
| Linux x64 | ubuntu-24.04 |
| Linux ARM64 | ubuntu-24.04-arm |
| macOS Intel x86_64 | macos-15-intel |
| macOS Apple Silicon ARM64 | macos-15 |
| Windows AMD64 | windows-2025 |
| Windows ARM64 | windows-11-arm |

## 使用边界
- 以上是 GitHub 官方文档列出的托管 runner labels；实际 CPU 架构以运行时 `platform.machine()` 输出为验收依据。
- runner image 与工具链会更新；本任务报告同时记录 runner label、实际架构与 CPython 完整版本。
- 托管 runner 结果不等于用户本地设备、嵌入式控制器或目标实时系统的性能/数值保证。
