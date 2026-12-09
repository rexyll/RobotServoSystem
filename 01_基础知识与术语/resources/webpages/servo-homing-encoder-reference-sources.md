# 机器人伺服编码器、回零与机械参考点资料摘要（56.185）

更新日期：2026-12-09  
归属：01.01 基本概念与定义  
用途：支持RBS-TERM-1167、1172、1174、1175、1180、1182、1183的项目工作定义和边界审查。所有通用术语仍由SRC-01-0123项目受控术语约定承担定义责任，外部资料用于验证实际产品/算法语义，不把厂商实现升级为通用标准定义。

## 1. 官方资料

| SRC ID | 资料 | 核验要点 | 适用边界 |
|---|---|---|---|
| SRC-01-0985 | HEIDENHAIN General Catalog 09/2026，第18页 | 绝对单圈提供一圈内角位置；绝对多圈进一步区分转数；增量编码器由参考点累计计数，参考标记用于重建参考 | HEIDENHAIN产品目录中的分类说明；不是所有厂商的统一产品规格 |
| SRC-01-0986 | Rockwell Studio 5000 Logix Designer v38 Motion Homing Config Attributes | Active homing通过轴运动产生事件；Passive homing等待外部事件而不主动命令运动；事件可涉及switch、marker和torque | Rockwell CIP motion axis实现例，不能直接代表CiA 402设备 |
| SRC-01-0987 | Beckhoff AX2000/2500 CANopen manual 07/2007，第94～95页 | 0x607C Home Offset描述application zero和machine zero之间差值；homing_method选择参考开关/Index相关方法，reference offset决定回零后位置 | 老版本、指定驱动产品；必须按目标型号/固件重新核验参数行为 |
| SRC-01-0988 | NumPy 2.5 numpy.unwrap | 根据period和相邻样本跳变补加/减整周期；默认阈值以半周期为基础 | 通用信号处理算法参考，不是编码器或伺服协议规范 |
| SRC-01-0989 | Siemens S7-1500/S7-1500T Axis Functions V6.0（STEP 7 V17），2021-05 | Homing mark可为编码器zero mark或数字输入边沿；reference cam从多个zero mark中选定标记；home position与homing mark存在offset | Siemens指定技术对象实现例 |

可复用既有来源：SRC-01-0515 Rockwell SERCOS/Analog motion homing；0516 Renesas CiA 402样例；0517 FAULHABER CANopen/CiA 402；0518 Siemens V20 homing；0522 ISO 9283机器人位姿性能测试范围；0123知识库术语约定v1.0。

## 2. 语义边界

### 单圈绝对值、多圈绝对值与软件展开

- 单圈绝对编码器直接给出一个旋转周期内的位置值；其一圈内绝对性不提供整圈累计历史。
- 多圈绝对编码器在声明的圈数范围内再提供转数信息。多圈结构、范围、掉电期间运动记录、恢复方式和电池状态必须按产品数据表核验。
- 多圈位置展开是对连续采样的周期位置序列按整数个周期补量。其前提是采样间隔内实际变化不超过算法可判别阈值；丢样/停机期间运动/重新上电后，单圈读数不能唯一恢复未知整圈数。
- 因此“绝对单圈”“绝对多圈”和“软件位置展开”是三个不同技术概念；多圈绝对反馈也不自动建立机器人机械基准。

### 机械参考点、Home Switch、Index/zero mark与Machine Zero

- 机械参考点是基准所在的机械层位置/事件，不等同于某个通用驱动器状态位或固定电气输入。
- Home Switch提供可重复检测的开关事件；触发电平/边沿、迟滞、去抖、接近方向、安装刚度和温度漂移都可能影响重复性。
- Encoder Index/zero mark属于编码器参考标记；reference cam可以把一个选定标记和机械位置建立联系，尤其在存在多个标记时。
- Machine Zero是指定机器坐标系中分配为零的坐标值。Home Offset可将机器参考和应用坐标零点分开；它不是物理开关位置或机械硬限位本身。
- 驱动器Home Offset、编码器内部零位参数、控制器轴坐标偏置和机器人运动学Joint Zero Offset应逐层登记，避免同一校正量重复叠加。

### 回零重复性与机器人位姿重复性

- 本库的Homing Repeatability是同一回零流程重复执行后参考坐标的一致性，测试对象是回零链路/轴参考。
- ISO 9283的Pose Repeatability是机器人按同一命令位姿和规定接近方向重复到达后的位姿散布；该指标可作相关背景，不能替代回零重复性定义。
- 回零测试必须固定并记录回零方法、有效边沿、方向、速度、负载、温度/热稳定状态、滤波、反馈采样以及测量基准，并记录重复次数与统计口径。

## 3. 资料访问与保存说明

- 本目录保存可核对的来源摘要、官方原始URL、版本/页码和范围说明；不在未确认许可前镜像标准全文或产品手册PDF。
- HEIDENHAIN 09/2026目录的网页文本索引可读取第18页关键段落；本轮web截图接口返回URL不可访问，因此未将其声明为图像页核验完成。
- Beckhoff 07/2007 PDF已尝试截图并读取第94页；截图显示0x607C、home_offset以及application zero与machine zero关系。产品版本较旧，不能替代目标驱动器手册。
- 本摘要不是标准全文、产品兼容性清单或设备调试指令。执行真实回零前必须按目标机构/驱动器/编码器型号、限位设计和风险评估验证。

### SRC-01-0990 — HEIDENHAIN：The difference between single-turn and multi-turn encoders（2020-04-27）
https://www.heidenhain.us/resources-and-news/difference-between-single-turn-and-multi-turn-encoders/

- 用于补充多圈计数结构边界：文章区分电池备份、齿轮计圈和Wiegand传感器方案。
- 多圈编码器会跨越一个360°周期记录转数，但具体产品的圈数范围、断电期间机械运动是否可跟踪、备用电池状态和恢复策略必须以型号手册为准。
- 与SRC-01-0985的HEIDENHAIN 09/2026产品目录配合使用；不将此技术文章当作所有厂商的产品规格。
