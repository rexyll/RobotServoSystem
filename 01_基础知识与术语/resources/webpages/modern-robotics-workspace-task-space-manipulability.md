# Modern Robotics：任务空间、工作空间与可操作度

- 来源 ID：SRC-01-0135
- 作者：Kevin M. Lynch、Frank C. Park
- 出版信息：Modern Robotics: Mechanics, Planning, and Control，Cambridge University Press；Northwestern University 官方在线教学补充
- 访问日期：2026-12-04
- 原始链接：
  - https://modernrobotics.northwestern.edu/nu-gm-book-resource/2-5-task-space-and-workspace/
  - https://modernrobotics.northwestern.edu/nu-gm-book-resource/5-4-manipulability/

## 核心核验摘要

1. 第 2.5 节明确区分构型空间、任务空间和工作空间。任务空间取决于任务如何自然表达；工作空间描述末端可达构型，不由具体任务定义。
2. 工作空间可以只描述末端笛卡尔位置，也可以包括末端姿态。可达位置若要求能够实现全部允许姿态，则属于灵巧工作空间的范畴。
3. 第 5.4 节把关节速度集合通过雅可比映射为末端速度椭球。椭球主轴方向和长度与矩阵特征值/奇异值相关，可用于观察局部方向性运动能力及接近奇异性的程度。
4. 教材区分速度可操作度椭球与力椭球；二者体现速度能力与力传递之间的对偶关系。
5. 第 5.4 节指出 6 维 body Jacobian 的角速度和线速度分量单位不同，可分别构造角速度与线速度椭球。工程上若合并为单一数值，必须显式处理尺度/归一化。

## 使用边界

- 这是教材及大学在线教学补充，不是 ISO/IEC 标准。
- 章节视频补充适合核对概念和推导结构，不应替代正式教材或特定机器人型号手册。
- 可操作度椭球是单个构型附近的局部微分运动描述，不等于全局工作空间。
- 不能只用最大臂展或单一可操作度数值评价具体工艺工作范围。

## 归档说明

本地保存本摘要与官方链接元数据；未复制教材全文、视频或受版权保护材料。
