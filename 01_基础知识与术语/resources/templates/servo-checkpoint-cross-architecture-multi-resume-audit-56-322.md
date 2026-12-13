# checkpoint 跨架构二次恢复审计模板（56.322）

## 初始 checkpoint
- 生产者平台 / Python：
- SHA-256：
- 初始状态 / resume_count / 已提交 replicate：

## 第一次恢复（跨架构）
- 消费者平台 / Python：
- 注入退出位置：
- 退出码：
- 磁盘状态：
- resume_count：
- 已提交 replicate：
- 结果文件是否发布（必须为否）：
- checkpoint SHA-256：

## 第二次恢复
- 退出码：
- 最终状态：
- resume_count：
- 最终 replicate 数：
- 结果文件是否发布（必须为是）：
- checkpoint SHA-256：

## 一致性
- RNG state：精确 / 容差 / 不一致
- attempt records：精确 / 容差 / 不一致
- observed fit：精确 / 容差 / 不一致
- Bootstrap 统计量数量：
- 跨平台比较：
- CI run / artifact：

## 限制
- 是否仅进程退出注入：
- 是否覆盖掉电/内核崩溃：
- Python / CPU / OS / libm范围：
- 是否涉及HIL或实物：
