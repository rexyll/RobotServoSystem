# scikit-robot：Reachability Map 开源实现文档

- 来源 ID：SRC-01-0139
- 文档：https://scikit-robot.readthedocs.io/en/latest/examples_guide/reachability_map.html
- 示例代码：https://github.com/iory/scikit-robot/blob/main/examples/reachability_map_demo.py
- 获取日期：2026-12-04

## 实现要点

1. 使用批量正运动学将关节构型映射到末端位置。
2. 提供随机采样和规则网格采样；网格总样本数随关节数呈指数增长。
3. 使用三维体素保存 reachability count、姿态 reachability index 和平均 manipulability 等字段。
4. 可通过姿态离散统计位置体素内可达姿态比例；文档示例使用 Fibonacci sphere sampling。
5. 体素边长可配置，较小体素提高空间表达细节但会增加内存和计算成本。

## 使用边界

- 这是开源实现示例，不是标准、同行评审结论或安全认证。
- 代码实现中的 reachability score 依赖采样数量、采样分布、体素尺寸和姿态离散。
- 不得将软件 API 输出的 reachable 布尔值解释为连续空间严格可达证明。

## 归档说明

保存文档摘要与源代码链接；未复制项目代码或其完整文档。
