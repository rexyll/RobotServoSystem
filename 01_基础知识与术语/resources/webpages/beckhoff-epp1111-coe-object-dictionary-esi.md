# Beckhoff EPP1111：CoE 对象目录与 ESI

- 文档版本：1.4，2023-01-30
- 官方 PDF：https://download.beckhoff.com/download/document/io/ethercat-box/epp1111en.pdf
- 访问日期：2026-12-04
- 相关章节：5.5 CoE objects

手册区分 ESI/XML 设备描述、离线对象目录和在线 CoE 对象目录，并给出 0x1A00 TxPDO Mapping、0x1C12 RxPDO Assignment、0x1C13 TxPDO Assignment、0x1C32 SM output parameter 等设备对象实例。手册建议保留 Startup list 以便设备替换后恢复参数。上述对象访问属性和映射能力是 EPP1111 产品示例，不可直接套用到伺服驱动器。
