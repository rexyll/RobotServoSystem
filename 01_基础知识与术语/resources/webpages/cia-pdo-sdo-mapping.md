# CiA：CANopen CC PDO/SDO协议与映射边界

> 核验日期：2026-12-06。本文是官方公开网页摘要，不是CiA 301规范全文。

## 官方来源

- **SRC-01-0553 — PDO protocol**：https://www.can-cia.org/can-knowledge/pdo-protocol/
- **SRC-01-0554 — SDO protocol**：https://www.can-cia.org/can-knowledge/sdo-protocol/
- **背景**：CiA 301 CANopen CC poster 2026：https://www.can-cia.org/fileadmin/cia/documents/brochures/canopen_cc_poster_A1_2026.pdf

## PDO（CANopen CC）

- PDO用于传输高优先级控制和状态信息；一个CANopen CC PDO由单个CAN CC帧承载，纯应用数据最多8 byte。此限制是CANopen CC帧的属性，不应推广到CANopen FD或EtherCAT CoE过程数据。
- 每个PDO需要通信参数记录和映射参数记录。通信参数包含CAN-Identifier/COB-ID与触发相关属性；映射参数描述本地对象字典中哪些信息被发送，以及接收数据存入何处。
- CiA页面列出的PDO触发类型包括设备事件/定时、CANopen CC远程请求、SYNC同步周期发送及设备事件触发并在下一SYNC发送的同步非周期类型。
- PDO mapping分为static、variable、dynamic等能力类别；变更能力和状态条件取决于设备声明和配置文件要求。
- CANopen CC常见对象区域：RxPDO communication parameter 0x1400–0x15FF；TxPDO communication parameter 0x1800–0x19FF；RxPDO mapping 0x1600–0x17FF；TxPDO mapping 0x1A00–0x1BFF。具体对象实现及设备限制需看profile与产品资料。

## SDO（CANopen CC）

- SDO是client/server服务，允许SDO client访问SDO server对象字典条目。它是对象访问服务，不等同于PDO。
- expedited transfer用于不超过4 byte的小数据；normal/segmented transfer以多个段传输；block transfer按块确认，CiA页面描述一个block最多127个segment。
- 是否支持客户端通道、服务器通道、各传输变体和Complete Access依设备能力决定。
- 上述帧数、字节数和分段规则均来自CANopen CC语境，不自动适用于EtherCAT CoE mailbox。

## 不可混淆的跨协议边界

1. EtherCAT CoE承载CANopen应用对象模型/服务，但EtherCAT周期过程数据不通过每周期SDO mailbox传输。
2. CoE是应用协议；Mailbox是EtherCAT非周期服务的通信通道；SDO是CoE/CANopen中的对象字典访问服务；三者层级不同。
3. CANopen CC PDO和EtherCAT CoE PDO共享对象/映射语义，但底层数据帧/过程数据通道不同。
4. CANopen FD另有USDO等服务，不得与CANopen CC SDO混称；本资料不推导CANopen FD的PDO帧容量或USDO实现细节。

## 使用边界

实际PDO数量、COB-ID、映射项、触发条件、SDO传输能力、通道数量和访问状态必须按CiA适用版本、EDS/ESI、对象字典、固件和设备手册核对。
