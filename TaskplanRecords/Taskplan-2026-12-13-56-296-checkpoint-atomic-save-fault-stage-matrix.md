# 56.296 — checkpoint 原子保存提交阶段故障矩阵

**状态：COMPLETED**

## 完成内容

- 新增 POSIX dir_fd checkpoint atomic-save fault matrix harness，直接调用生产 `_checkpoint_lock()`、`_load_or_create_checkpoint()` 与 `_save_checkpoint_atomic()`。
- 注入 5 类 EIO：临时文件创建、17-byte partial write 后失败、临时文件 fsync、atomic replace、replace 后 parent-directory fsync；另有成功控制组。
- 每个场景验证原目标文件 bytes、marker 新旧版本、integrity SHA-256、临时文件残留和 loader 恢复能力。
- 更新 `.github/workflows/servo-fracas-taxonomy-validation.yml`，运行故障矩阵并上传 artifact。
- 归档研究报告、数据集、CSV template、方法说明与 Mermaid 流程图；同步根 README 和章节 README。

## 关键结果

- 临时创建、partial write、文件 fsync、replace 四类 replace 前故障均返回 EIO/errno 5，旧 checkpoint 的 880 bytes 原样保留，新版本未可见。
- parent directory fsync 注入发生在 replace 成功后：新 checkpoint 881 bytes 已可见、integrity 正确、loader 可恢复，但目录项的 crash durability 未确认。
- 正常控制组成功完成 replace 与目录同步。
- 六个场景均 integrity valid、resume load success、temporary files left = 0。
- CI Run [49078835977](https://github.com/rexyll/RobotServoSystem/actions/runs/49078835977)，Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 三个 jobs 全部 success；checkpoint suite 110/110；interval helper 7/7；fault matrix 6/6。

## 主要提交

- fault-matrix harness：`129e1d18df53e0f7478e0418feddbd58c05c655c`
- corrected resume-count assertion：`021515ca7aedf484639f008ecbbadd53fe7f0fc7`
- CI integration：`204ef452f7d891a1c347b098ddfe19bc14705dee`

## 不变项和限制

未修改生产保存逻辑、checkpoint v2、lock metadata v1、flock、durability policy、默认 interval=5、算法、CLI 参数。实验是 hosted-runner POSIX userspace EIO 注入，不是操作系统崩溃或物理断电验证。V1.0 冻结基线 23/269 不变，只使用 main。

研究游标：56.296 完成；01.01 进行中，01.02 未启动。
下一步：56.297 可转向 checkpoint 原子保存后读取/验证路径，检查 replace 后异常恢复时的状态识别与 CLI 端重复启动/重试流程。
