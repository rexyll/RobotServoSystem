# Servo CLI 独立运行目录分配方法（56.301）

## 目标与适用范围

本方法为每次独立分析分配唯一运行目录，隔离输入快照、checkpoint、输出 JSON 和日志。它面向现有可恢复的 bootstrap precision CLI，不改变原 CLI 对已有输出文件的原子替换行为。

## 目录分配器行为

使用 resources/tools/prepare_servo_run_directory.py：

1. 读取输入文件的原始字节，要求 UTF-8 JSON 对象。
2. 从可选 case_id 生成仅含小写 ASCII 字母、数字和连字符的显示 slug；case_id 不是唯一身份。
3. 计算输入文件原始字节的 SHA-256。
4. 以 UTC 时间、slug 和 12 位随机十六进制后缀构造目录名。
5. 使用 mkdir(mode=0700) 且不允许 exist_ok 的方式创建目录；若名称已存在则换后缀重试。随机后缀不是唯一性证明，exclusive mkdir 才是最终冲突检查。
6. 创建输入、checkpoint、output、logs 和 metadata 子目录；在 input/case.json 保存原始输入字节，在 metadata/run.json 写入版本化布局 manifest。
7. 输入快照与 manifest 文件使用 exclusive create、0600 权限提示和文件 fsync。创建目录的父目录项没有执行独立目录 fsync，因此本工具不承诺异常断电后的目录分配持久性。

## 固定目录布局

| 相对路径 | 用途 | 生命周期 |
|---|---|---|
| input/case.json | 本次运行的准确输入字节快照 | 分配后只读，不替换 |
| checkpoint/bootstrap-checkpoint.json | 可恢复执行状态 | CLI 原子更新 |
| checkpoint/bootstrap-checkpoint.json.lock | checkpoint sidecar flock | 持久保留，不手动删除 |
| output/result.json | 最终输出 JSON | CLI 原子发布，可由同一运行的恢复重试替换 |
| logs/stdout.log | 标准输出日志 | 由启动器写入 |
| logs/stderr.log | 标准错误日志 | 由启动器写入 |
| metadata/run.json | 目录身份和固定路径布局 | 分配时写入，不是结果提交记录 |

## 首次执行

在仓库根目录运行：

```bash
umask 077
RUN_INFO="$(python 01_基础知识与术语/resources/tools/prepare_servo_run_directory.py \
  --runs-root ./servo-runs \
  --input-json ./path/to/case.json)"

RUN_DIR="$(printf '%s' "$RUN_INFO" | python -c 'import json,sys; print(json.load(sys.stdin)["run_directory"])')"
INPUT_JSON="$RUN_DIR/input/case.json"
CHECKPOINT="$RUN_DIR/checkpoint/bootstrap-checkpoint.json"
OUTPUT="$RUN_DIR/output/result.json"

python 01_基础知识与术语/resources/tools/servo_motor_thermal_profile_bootstrap_precision.py \
  "$INPUT_JSON" \
  --checkpoint "$CHECKPOINT" \
  --checkpoint-every-replicates 5 \
  --output "$OUTPUT" \
  > "$RUN_DIR/logs/stdout.log" \
  2> "$RUN_DIR/logs/stderr.log"
```

保存打印得到的 RUN_DIR 路径，作为本次执行实例的操作入口。启动器每次调用分配器都会创建一个新的运行目录；不要为了恢复而再次分配。

可直接查看并执行 `resources/examples/servo-run-directory-launch-example-v1.sh`，其参数依次为输入 JSON 和 runs root。脚本只演示首次分配与首次执行；发生失败后必须保留打印出的原 RUN_DIR，按下文方式直接重用原路径，不要重新运行分配器。

## 中断后的恢复

恢复同一次计算时，直接重用该运行目录中的三个固定路径：

```bash
umask 077
RUN_DIR="./servo-runs/<原有运行目录名>"
python 01_基础知识与术语/resources/tools/servo_motor_thermal_profile_bootstrap_precision.py \
  "$RUN_DIR/input/case.json" \
  --checkpoint "$RUN_DIR/checkpoint/bootstrap-checkpoint.json" \
  --checkpoint-every-replicates 5 \
  --output "$RUN_DIR/output/result.json" \
  > "$RUN_DIR/logs/stdout.retry.log" \
  2> "$RUN_DIR/logs/stderr.retry.log"
```

不要在恢复时使用新输入文件、新 checkpoint 或新输出路径；若输入定义、源码指纹或 Python 环境与 checkpoint 不兼容，现有 CLI 应拒绝恢复，而不是把新计算混入旧运行目录。

若 CLI 非零退出，output/result.json 可能仍为旧结果、缺失，或已经是新结果但目录同步未获确认。按照 56.299 的消费者规则同时检查 checkpoint、输出 JSON 和日志；不要仅凭 basename 存在性或退出码认定发布状态。

## 身份与校验语义

- run_directory_id：目录分配身份；不是 bootstrap 算法中每次 replicate 的 run_id。
- input_json_sha256：输入源文件原始字节摘要；与 checkpoint 的 run_definition_sha256 不是同一算法，也不能替代它。
- case_id：可读标签，不具唯一性。
- manifest：只描述目录布局和输入快照；它不包含输出摘要，也不把 checkpoint 与结果 JSON 变成跨文件事务。
- output/result.json：完成后仍应检查 JSON 可解析、checkpointing.status 为 COMPLETED、checkpointing.checkpoint_path 指向本运行目录的 checkpoint 文件。
- checkpoint lock sidecar：不要在运行进程可能持有锁时删除或手动重建。

## 并发、权限和平台边界

- 不同运行目录可并行执行；不要让不同运行共享 checkpoint、lock 或 output basename。
- POSIX 新运行目录/子目录默认 0700，工具创建的输入快照和 manifest 文件为 0600。日志由 shell 重定向创建；示例启动器先设置 `umask 077`，从而使日志文件保持 owner-only。Windows 上 Python mode 参数不等同于已验证的 NTFS ACL；需依赖部署账户及父目录 ACL 控制读取权限。
- runs root 可预先存在；工具不会自动修改既有 root 的权限。建议由操作者将其放在仅运行账户可写的受控目录。
- 不覆盖 NFS/SMB、分布式文件系统、真实掉电持久性或物理伺服/HIL。
