# Reference notes — Servo CiA 402 state and mode coherence (56.439)

Access date: 2026-12-19. These are protocol/vendor documentation sources for application-layer semantics, not a universal drive conformance certificate.

## SRC-01-1272 — Texas Instruments EtherCAT SubDevice CiA 402 example (AM261x SDK 2025)
URL: https://software-dl.ti.com/processor-industrial-sw/esd/ind_comms_sdk/am261x/2025_00_00_08/docs/am261x/ethercat_subdevice/example2.html

Official TI SDK example describes CiA 402 FSA as independent of the EtherCAT State Machine (ESM); the drive state determines accepted commands and whether high power is applied. Host commands are sent through Controlword 0x6040, current state is indicated by Statusword 0x6041. The documentation lists common statusword bits and common FSA values, and identifies 0x6060 as mode request and 0x6061 as mode display. It is an SDK implementation example; product support, exact mapping and behavior must still be checked against the selected drive manual and ESI.

## SRC-01-1273 — Yaskawa Σ-V-SD EtherCAT (CoE) Communications Reference, SIEP S800000 95D
URL: https://www.yaskawa.com/delegate/getAttachment?cmd=documents&documentId=SIEPS80000095&documentName=SIEPS80000095D_3_0.pdf

Sections 3.1 and 4.7 describe Controlword 0x6040 / Statusword 0x6041 and operating-mode objects 0x6060 / 0x6061. The document explicitly distinguishes the master-selected mode from the actual activated mode reported by the drive. It further states that the master is responsible for updating mode-specific process-data objects together with mode selection; some listed mode changes can start immediately depending on Controlword bits. This behavior applies to the documented Sigma-V-SD product family, not every CiA 402 drive.

## SRC-01-1274 — SIEB & MEYER SD4x Drive Controller EtherCAT Connection, D-00000358.5, 2025-08-19
URL: https://www.sieb-meyer.com/fileadmin/04_Downloads/Downloads/SD4/software-documentation/English/SD4x_EtherCAT-Connection.pdf

Sections 2.3 and 2.5 describe the device state machine, Statusword, vendor extensions, and Modes of Operation / Modes of Operation Display. The manual explicitly labels some Statusword bit assignments (e.g. drive setup tool, current limit, STO and initialization flags) as SIEB & MEYER-specific and warns they may differ for other manufacturers. It also presents the active mode through 0x6061. This is a concrete example for preserving vendor-specific bit ownership.

## SRC-01-1275 — Moog MSD Servo Drive User Manual, CA65647-001 Rev 2.0, 2020-03
URL: https://www.moogsoftwaredownload.com/content/dam/sites/moog-software-download/msd/documents/Moog-ServoDrives_MSD_Com_CA65647-2020_03-en.pdf

Chapter 10 explains that Controlword drives the state machine while Statusword reports its state; internal events also affect transitions. The manual notes the drive's specific status constrains which control commands are accepted. Chapter 12 describes 0x6060 selection and 0x6061 actual mode display, and mode-specific Controlword/Statusword bits. It is manufacturer documentation for the listed MSD family and must not be generalized without checking target model/firmware.

## Source-quality and implementation notes

- Use the common CiA 402 state list and common state-word patterns only as an adapter baseline. Keep raw 0x6041 values and raw manufacturer extension bits for diagnosis.
- Pin vendor ID, product code, revision, firmware, adapter version, ESI / PDO mapping revision, and supported-mode evidence.
- Do not infer drive state from the transmitted controlword or infer EtherCAT ESM state from CiA 402 status.
- 0x6060 is a request; 0x6061 is the active mode display. Do not decode mode-dependent values/bits as the requested new mode until display echo and PDO-cycle coherence are established.
- If a drive does not implement an optional supported-modes object, require an explicit, reviewed model-specific adapter capability manifest; absence of an object is not a positive capability claim.
- The state/mode tests are only deterministic software fixtures. They do not perform bus I/O or verify device conformance, STO, brake behavior, power stage state or physical motion.
