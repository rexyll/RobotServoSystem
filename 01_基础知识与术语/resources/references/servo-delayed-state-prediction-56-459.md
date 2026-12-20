# 56.459 来源摘要：延迟反馈下的状态预测与外推误差界

## SRC-01-1372 — MathWorks, Kalman Filtering (R2026b)
- 页面：https://www.mathworks.com/help/control/ug/kalman-filtering.html
- 访问日期：2026-12-20。
- 相关内容：时间更新/状态预测与测量更新/校正的区分；滤波器在有状态空间模型与噪声假设时进行预测与测量校正；噪声协方差的获取背景。
- 本专题仅引用概念，不实现 Kalman filter，也不把随机协方差解释为确定性最坏误差界。

## SRC-01-1373 — MathWorks, Linear Kalman Filters (R2026b)
- 页面：https://www.mathworks.com/help/control/ug/linear-kalman-filters.html
- 访问日期：2026-12-20。
- 相关内容：位置/速度状态、常加速度模型的离散状态转移，以及状态协方差按状态转移矩阵传播的公式。
- 本专题借鉴状态预测与误差传播的区分，不复制其随机协方差算法；使用独立声明的确定性绝对上界。

## SRC-01-1374 — MathWorks, Control of Processes with Long Dead Time: The Smith Predictor (R2026b)
- 页面：https://www.mathworks.com/help/control/ug/control-of-processes-with-long-dead-time-the-smith-predictor.html
- 访问日期：2026-12-20。
- 相关内容：Smith predictor 依赖被控对象模型和延迟/死区估计；模型失配影响预测补偿表现。
- 本专题不实现 Smith predictor，也不实现控制器补偿。

## SRC-01-1375 — Selivanov and Fridman, Predictor-based networked control under uncertain transmission delays, Automatica, Volume 70, August 2016, pp. 27–37
- DOI：https://doi.org/10.1016/j.automatica.2016.03.009
- 作者公开版本：https://www.tau.ac.il/~fridman/Predictor_Networked_Control.pdf
- 访问日期：2026-12-20。
- 相关内容：网络化控制中的预测控制结构、传输延迟不确定性与残余误差；用于强调延迟估计误差本身也会导致预测失配。
- 文献中的系统条件和定理不作为本项目通用稳定性保证。
