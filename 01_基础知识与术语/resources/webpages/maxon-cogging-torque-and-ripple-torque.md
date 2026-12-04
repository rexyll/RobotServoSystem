# maxon — Cogging torque and torque ripple

- 官方来源：
  - https://support.maxongroup.com/hc/en-us/articles/6726327972252-Meaning-and-impact-of-Cogging-torque-and-Ripple-torque
  - https://support.maxongroup.com/hc/en-us/articles/25308916177436-PWM-current-ripple-Torque-ripple-Cogging-ripple-What-is-the-cause
- 获取日期：2026-12-04
- 对应来源 ID：SRC-01-0031

## 可核验要点

- 齿槽转矩来自永磁体与定子齿槽的磁相互作用，具有转子位置相关性。
- 换相方式可引入额外转矩脉动；块换相和正弦/FOC 的转矩品质不同。
- PWM 电流纹波是电气电流波动，不应与机械输出转矩脉动或齿槽定位力矩混为一谈。
- 正弦换相可以降低换相相关脉动，但不会自动消除电机结构自身的齿槽转矩。

## 使用边界

厂商文章中的百分比、产品示例和补偿能力属于对应产品/工况。报告测试结果时应声明通电状态、控制模式、转速、负载、测量端口和滤波设置。
