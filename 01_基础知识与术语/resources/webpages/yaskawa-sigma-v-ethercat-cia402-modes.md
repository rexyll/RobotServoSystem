# Yaskawa Σ-V EtherCAT (CoE) 模块：CiA 402 运行模式

- 手册：SIEP C720829 04B
- PDF：https://www.cospa.ru/upload/iblock/c6e/S5_EtherCAT_TM_EN_SIEP_C720829_04B_1_0.pdf
- 访问日期：2026-12-04
- 相关章节：7.2、7.3.1–7.3.4、8.10–8.12、对象 0x6060/0x6061/0x60C1/0x60C2/0x60B1/0x60B2

手册说明该 Σ-V/SGDV EtherCAT 选件支持 PP、PV、PT、IP、CSP、CSV、CST；IP 使用插补数据记录 0x60C1 和插补周期 0x60C2；CSP 目标位置按绝对值解释，并可使用速度/转矩偏置对象 0x60B1/0x60B2。不同模式的切换行为并不一致，手册对立即启动、停止和控制字条件分别作出说明。上述结论仅适用于该产品系列及对应固件/选件。
