# 56.222 Bootstrap缓存与checkpoint实现依据

## Python 3.12 官方random文档

- 页面：https://docs.python.org/3.12/library/random.html
- 访问日期：2026-12-10
- 相关接口：Random.getstate()、Random.setstate(state)。
- 文档定义：getstate()返回捕获生成器当前内部状态的对象，该状态可传给setstate()以恢复生成器原状态。
- 文档同时说明random模块的多数算法和seed算法可能跨Python版本变化。因此本项目checkpoint同时记录Python实现、完整版本号、random state version，并拒绝跨版本/实现恢复。
- 适用范围：为同一环境内的逐复制PRNG状态保存/恢复提供接口依据；不构成跨平台/跨版本的随机序列承诺。

## Python 3.12 官方os文档

- 页面：https://docs.python.org/3.12/library/os.html#os.replace
- 访问日期：2026-12-10
- 相关接口：os.replace(src, dst)。
- 文档说明：若成功，替换/重命名操作在POSIX要求下是原子的；源和目标位于不同文件系统时可能失败。
- 本项目在checkpoint目标目录中创建临时文件，写入后flush/fsync，再调用os.replace；该设计避免跨文件系统替换。平台支持时追加目录fsync。
- 适用范围：支持checkpoint文件在可见状态上避免半写入JSON；不表示所有文件系统、存储设备或掉电情形均提供相同持久性保证。

## 项目解释边界

Python文档定义的是API行为，不是统计方法。56.222缓存复用不增加Bootstrap独立样本数、不降低目标LR分位数的抽样误差，也不改变56.221端点稳定判据。每次计算仍使用固定null模型与原有随机数序列；只跳过已完成attempt对应的重复模拟/拟合。
