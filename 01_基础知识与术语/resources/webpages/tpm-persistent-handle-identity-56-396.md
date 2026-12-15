# TPM persistent object handle 与 Name 核验说明 — 56.396

访问日期：2026-12-15

## TCG 规范依据
- TPM 2.0 Library Part 1 Version 185, §12.6–12.7：transient handles 与 persistent handles 生命周期不同；TPM2_Startup 刷新 transient objects；TPM2_EvictControl 将 transient object 变成 TPM NV 中的 persistent object；调用方指定 persistent handle；对象被删除后该 handle 可以重新分配。
- TPM 2.0 Library Part 3 Version 185：TPM2_ReadPublic 返回 object public area、Name 和 Qualified Name；TPM 对 Name 的计算可直接返回调用方。

## tpm2-tools 使用注意
- tpm2_evictcontrol(1)：支持将 transient object persist 到指定 persistent handle，或 evict persistent handle；支持输出 serialized handle。
- tpm2_readpublic(1)：可为 persistent raw handle 输出 Name / Qualified Name；文档警告 serialized-handle 选项不负责验证期望 Name，调用方必须比较实际 Name。
- 因此 persistent handle 是 locator，应用必须在使用前把 TPM 返回 Name/Qualified Name 与受认证 registry 中保存的期望值比较。

## 推荐 reconciliation
1. 先验证 TPM EK/attestation device identity 和 NV witness binding。
2. 查询 persistent handles，逐个 ReadPublic。
3. 用 Name、Qualified Name、public attributes 和 hierarchy 找到唯一匹配对象。
4. 只允许唯一匹配对象更新 locator；slot 被不同对象占用、对象丢失或多重匹配均 fail closed。
5. 不要因 raw handle 存在就直接 HMAC，不要自动 evict/覆盖当前槽位。

## 证据限制
tpm2-tools 文档是工具级操作说明；TPM 对象生命周期和命令行为以 TCG TPM 2.0 Library v185 为规范依据。当前仓库测试是 FakeTPM 状态模型，不是实机验证。
