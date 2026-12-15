# O_TMPFILE + linkat + renameat2 原子发布审计清单（56.370）

- [ ] 在目标文件系统/挂载点中创建 O_TMPFILE。
- [ ] 完成 payload 写入与文件 fd fsync；记录这不等于目录项已持久化。
- [ ] 使用唯一 staging basename，避免与其他 publisher 冲突。
- [ ] linkat 成功后确认 staging 指向匿名 fd 的同一 dev/inode。
- [ ] 明确 staging 名从 linkat 成功起就对目录访问者可见。
- [ ] 最终替换使用 renameat2(flags=0)；确认旧 reader fd 仍引用旧 inode。
- [ ] 禁止覆盖时使用 RENAME_NOREPLACE，并验证目标存在时 EEXIST。
- [ ] RENAME_NOREPLACE 需按目标文件系统验证支持；EINVAL/EOPNOTSUPP 不应静默当成成功。
- [ ] rename 成功后确认 staging 消失，final 指向新 inode。
- [ ] 将 rename 运行时原子可见性与崩溃持久性分开表述。
- [ ] 若要求目录项持久化，设计并验证相关目录 fd fsync 与错误恢复顺序。
- [ ] 为 linkat 后、rename 前进程崩溃留下的 staging 名设计清理和恢复策略。
- [ ] 对 NFS/远程文件系统单独处理错误后状态核验。
- [ ] 未执行掉电/故障注入时，不得声称 crash consistency 或 power-loss durability 已通过。
