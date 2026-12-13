# checkpoint 备份传输与接收端校验审计模板（56.325）

## 发送端
- checkpoint / run definition：
- source fingerprint / Python environment：
- 已提交 attempt 数 / resume_count：
- 备份 SHA-256 / size：
- manifest 独立存放位置与访问控制：

## 传输中断
- 传输协议/通道：
- 中断点/已接收字节：
- staging 文件名：
- 正式接收文件是否存在：
- 中断后 staging 是否隔离/清理：

## 完整传输与重复投递
- 接收字节数：
- 接收 SHA-256：
- manifest 校验：
- 原子提升操作：
- 重复投递策略：
- 已有有效副本是否保持不变：

## 损坏数据拒绝
- 损坏方式：
- 摘要不匹配：
- 是否阻止提升：
- 有效副本是否保持不变：

## 接收端恢复
- run-definition fingerprint：
- source fingerprint：
- environment fingerprint：
- 生产 loader 接受/拒绝：
- 最终状态 / resume_count / attempt 数：
- 与不中断基线比较：
- 发送端原始备份是否不变：

## 安全边界
- 是否有传输加密与双向身份认证：
- manifest 是否签名：
- 备份与 manifest 是否分离存储：
- 接收端文件权限/原子替换/目录同步：
- 真实网络与故障切换演练范围：
