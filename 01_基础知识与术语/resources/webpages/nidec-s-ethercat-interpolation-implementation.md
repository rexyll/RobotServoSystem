# Nidec S-EtherCAT：IP/CSP 插补实现细节

- 手册 PDF URL：https://www.nidec-netherlands.nl/media/2213-opties-en-accessoires-si-ethercat-user-guide-en-iss4-0478-0152-04.pdf
- 访问日期：2026-12-04
- PDF 封面：Part Number 0478-0152-05，Issue 5（URL 文件名包含 iss4，封面版次与 URL 文件名不一致，按封面记录）
- 相关章节：7.5.4、7.5.5、表 7-53、7-75

手册要求 IP 同步插补使用固定公共插补周期，插补周期需为控制环周期的整数倍；该产品实现仅支持线性插值，输入缓冲为一个记录的 FIFO，且插值过程带一个插补周期延迟。0x60C2 的有效值和时间单位需按该产品手册设置。CSP 也描述为线性插补，并有一个运行模式周期的延迟。以上均为该设备实现细节，不是 CiA 402 对所有产品的统一性能要求。
