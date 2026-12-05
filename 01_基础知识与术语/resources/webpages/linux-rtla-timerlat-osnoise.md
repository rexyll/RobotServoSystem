# Linux rtla：timerlat与osnoise资料摘要

- 官方资料：
  - https://docs.kernel.org/tools/rtla/rtla.html
  - https://docs.kernel.org/tools/rtla/rtla-timerlat.html
  - https://docs.kernel.org/tools/rtla/rtla-osnoise.html
- 访问日期：2026-12-05
- 对应来源：SRC-01-0504

## 核对要点
- rtla是Linux实时分析工具集合，利用内核跟踪能力分析实时属性和异常原因。
- timerlat tracer观察定时器IRQ处理与线程处理延迟，并可结合osnoise tracepoint提供事件线索。
- osnoise tracer观察操作系统运行期间的噪声，并统计不同干扰来源。
- 工具包含top/hist等输出方式，可用于定位长尾延迟和干扰。

## 使用边界
rtla测量的是内核定时器/调度和OS噪声相关对象，不等于机器人控制任务的WCET、EtherCAT传输延迟或机械动作误差。应与应用级埋点和硬件时间戳联合使用。
