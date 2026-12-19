# Reference notes — Servo diagnostic event history and recovery evidence (56.440)

Access date: 2026-12-19. Protocol details and buffer semantics vary by device, profile revision and firmware. Vendor-specific examples below are not a universal implementation contract.

## SRC-01-1276 — CAN in Automation (CiA): Special function protocols / Emergency (EMCY)
URL: https://www.can-cia.org/can-knowledge/special-function-protocols

CiA describes EMCY as a CANopen special-function protocol triggered by device-internal errors. The frame contains the one-byte Error Register (object 0x1001), a 16-bit emergency error code, and up to five bytes of manufacturer-specific information. A producer sends an emergency message once per error event; consumers may take application-specific action. Do not infer consumer reaction or a complete fault history from the one event notification.

## SRC-01-1277 — Zaber: CANopen Protocol Manual
URL: https://www.zaber.com/protocol-manual?protocol=CANopen

The manual differentiates:
- 0x1001 Error Register: current active error indication in this product implementation.
- 0x603F Error Code: most recent error code; its retained value does not by itself show that the condition is still active.
- Emergency messages: event notifications indicating a condition becoming present or cleared, with axis scope in this implementation.
- 0x10F3 Diagnosis History: contextual history of error, warning and information messages; records can include severity, local timestamp, ESI Text ID and axis parameter.
- Fault reset: the controlword reset is edge-triggered in this product implementation; successful transition depends on existing fault conditions having been resolved, and some conditions require manual intervention.

Important details of the specific 0x10F3 implementation: it has a bounded 128-message buffer, newest/acknowledged pointers, wrap/overwrite indication, local nanosecond timestamps and an axis parameter. The device local timestamp is not a global UTC/PTP time. Use this as an implementation example only.

## SRC-01-1278 — ABB Automation Builder: EtherCAT Slave Diagnostics History (0x10F3)
URL: https://help.plc.abb.com/AB270_en/_ecat_edt_slave_diagnosis_history.html

The ABB EtherCAT diagnostics-history view reads object 0x10F3 when the ESI DiagHistory attribute is configured. New messages are indicated as N; acknowledged messages are indicated as Q. Acknowledge changes the message review flag, not the underlying physical fault state. This source describes the Automation Builder UI's treatment of the history object.

## SRC-01-1279 — Kollmorgen AKD2G: Emergency Object (EMCY)
URL: https://webhelp.kollmorgen.com/AKD2G/English/Content/AKD2G%20CANopen/CANopen_06_04_04%20Emergency%20Object%20EMCY.htm

For the documented AKD2G implementation, EMCY is event-triggered; the last ten emergency error codes are available from 0x1003. The manual describes states where one error is reset but other errors remain, and only after all errors are reset does the cleared/no-error EMCY indication appear. This is specific to AKD2G behavior.

## SRC-01-1280 — Synapticon: Firmware error codes (documentation version 5.6.46)
URL: https://doc.synapticon.com/node/sw5.1/errors_warnings/errors_firmware.html

The documentation lists the device's 0x603F error codes and states that each firmware error also has a dedicated Error Report Object entry explaining the trigger. This illustrates that a last-error code alone may need a richer report object for root-cause context. Code meanings remain firmware/product dependent.

## SRC-01-1281 — Kollmorgen AKD2G EtherCAT synchronization warning/fault F7011 application note
URL: https://www.kollmorgen.com/sites/default/files/2024-01/AKD2G%20EtherCAT%20synchronization%20error%20F7011.pdf

The note documents W7011 as a warning latched on first occurrence and requiring clearing faults to clear the warning in the described firmware. It further records a firmware change that reclassified the same synchronization monitor from warning W7011 to fault F7011. This shows that severity and code interpretation may change with firmware revision; the exact product/firmware manual must be pinned.
