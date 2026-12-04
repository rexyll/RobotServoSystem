# Mitsubishi Electric — Load-to-motor inertia ratio

- 来源：Mitsubishi Electric AC Servo System instruction manuals
- 官方资料：
  - https://www.mitsubishielectric.com/dl/fa/document/manual/servo/ib0300473eng/ib0300473enge.pdf
  - https://www.mitsubishielectric.com/dl/fa/document/manual/servo/ib0300478eng/ib0300478engk.pdf
- 获取日期：2026-12-04
- 对应来源 ID：SRC-01-0028

## 可核验要点

- 手册将负载/电机惯量比作为伺服调谐参数，并说明可通过加减速过程中的电流与速度信息进行估计。
- 特定参数的默认值、范围、估计模式和自动调谐行为属于具体驱动器系列/固件。
- 手册提示惯量比设置与实际负载不符可能引发超调等异常行为。
- 部分电机规格表给出的推荐惯量比与额定转速、再生能力和选型软件相关。

## 使用边界

不得把某系列推荐值当作所有伺服电机通用上限。必须核对负载惯量定义、是否含传动件、固件版本、调谐模式和应用工况。仅保存官方链接与摘要，不复制手册全文。
