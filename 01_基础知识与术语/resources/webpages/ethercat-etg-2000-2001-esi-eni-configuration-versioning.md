# EtherCAT Technology Group — ESI/ENI 配置资料

- 发布机构：EtherCAT Technology Group (ETG)
- 官方资料页（ETG.2000 ESI）：https://www.ethercat.org/en/downloads/downloads_6a46d45ea33c47ecb2bb2686bba963ec.htm
- 官方资料页（ETG.2100 ENI）：https://www.ethercat.org/en/downloads/downloads_A82793500EF241BD9DDAC68C6A4CE4F0.htm
- EtherCAT 技术说明：https://www.ethercat.org/technology/
- 访问日期：2026-12-05
- 版本核验：ETG.2000 V1.0.18（Release，2025-05-26）；ESI Schema V1.21（Release，2025-05-26）；ETG.2100 当前下载页需以 ETG 最新发布记录复核
- 核验等级：E1（ETG 官方资料页）

## 核心内容

ETG 将 ESI 定义为 XML 设备描述，包含从站支持的功能、过程数据及映射选项、邮箱协议和同步模式等信息；网络配置工具使用 ESI 进行离线/在线配置。ETG.2000 规定 ESI XML 结构和 Schema。ETG.2100 定义 ENI 文件结构；ENI 描述已配置的 EtherCAT 网络段，包含从站、拓扑和网络信息，可由配置工具生成并导入主站。

## 机器人伺服系统映射

配置仓库应分别管理原始厂商 ESI、经过验证的 ESI Schema、工程工具生成的 ENI、主站工程、从站身份清单、PDO 映射、初始化命令、DC/同步设置和拓扑快照。文件名之外还需记录厂商、产品代码、修订号、文件版本、来源、哈希、适用主站/工具版本及测试结果。ESI 文件与实际从站固件/硬件修订不匹配时，不能仅凭 XML 可解析就认定兼容。

## 版权与适用边界

ETG 下载页明确限制复制、分发或镜像受版权保护的规范文件。本仓库仅归档公开页面的事实摘要和链接，不复制受限规范正文。ESI/ENI 是描述/配置工件，不自动证明现场拓扑、PDO、DC 或实时行为正确；必须结合设备身份和主站实际配置验证。
