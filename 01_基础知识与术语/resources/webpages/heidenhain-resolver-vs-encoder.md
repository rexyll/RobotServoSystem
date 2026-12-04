# HEIDENHAIN：旋转变压器与编码器比较

- 来源：SRC-01-0054
- 官方网页：https://www.heidenhain.us/application-stories/resolvers-vs-encoders-for-motion-control/
- 选型文章：https://www.heidenhain.us/resources-and-news/right-encoder-for-a-servo-motor/
- 获取日期：2026-12-04；证据等级 E1

旋变通过励磁与正余弦模拟输出提供角度信息，通常需要 RDC 或 DSP/模拟前端解算；其应用需要考虑励磁频率、电压、跟踪速率、滤波、相位补偿和转换器性能。编码器可为增量或绝对类型，接口可能为数字脉冲或串行协议，驱动器必须与具体接口兼容。

分辨率不能代替准确度，数字输出也不意味着整机测量没有安装误差。技术比较应结合环境、速度范围、接口能力、测量性能和成本，不宜做脱离应用的绝对优劣判断。
