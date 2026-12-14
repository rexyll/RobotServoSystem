# checkpoint staging 创建权限与 umask 并发审计模板（56.333）

## 进程环境
- OS / kernel：
- Python：
- 服务进程 UID/GID：
- 是否多线程 / 多任务：
- 基线 umask：
- 是否存在代码临时修改 umask：

## 文件创建
- 文件用途（checkpoint / staging / log / output）：
- 创建 API：
- 请求 mode：
- 创建瞬间实际 mode：
- 是否通过 fd 后续 fchmod：
- 最终发布 mode：

## 并发时序
- 修改 umask 的线程/模块：
- 临时 umask：
- 其他线程文件创建时间窗口：
- 观察到的实际 mode：
- 是否恢复原始 umask：
- 恢复是否在 finally 完成：

## 安全策略
- 私有 staging 是否在创建时显式请求 0600：
- 是否错误依赖 umask 设置：
- 是否存在创建到 fchmod 的暴露窗口：
- 是否评估默认 ACL / MAC：
- 是否只为测试侧模型，未变更生产实现：
