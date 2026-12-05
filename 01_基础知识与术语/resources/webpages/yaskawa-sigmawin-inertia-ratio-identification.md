# Yaskawa SigmaWin+：惯量比辨识操作参考

- 官方资料：https://www.yaskawa.de/Global%20Assets/Downloads/Technical_Documentation/Servo_Drives/Sigma7_Series/S7_SigmaWinPlus/SigmaWinPlus_Online_Manual_SIEP_S800001_48.pdf
- 文档：SigmaWin+ Online Manual，Sigma-7 Component；访问日期：2026-12-05。
- 核心内容：工具提供自动惯量比辨识和手动输入方式；自动辨识结束后，手册提示执行软件复位。自动整定可使用主机控制器的位置指令，也可使用驱动器内部自动运行指令。
- 工程映射：辨识结果应绑定软件版本、设备身份、测试命令和复位状态；不得把辨识值脱离测试条件单独保存为“通用惯量参数”。
- 限制：仅作为Sigma-7工具行为案例；复位要求和测试方式不适用于所有驱动器。
- 核验等级：E1（Yaskawa官方工程软件手册）。
