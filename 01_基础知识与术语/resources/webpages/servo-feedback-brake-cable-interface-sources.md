# Feedback, brake, cable and firmware interface source notes — 56.206

获取日期：2026-12-09。仅登记官方文档链接、版次、印刷页码和摘要，不保存手册全文。

## SRC-01-1025 — Delta ASDA-A3 Series Servo Drive User Manual

- Publisher: Delta Electronics.
- Revision: English edition 2024-01-24.
- Official PDF: https://filecenter.deltaww.com/Products/download/06/060201/Manual/DELTA_IA-ASD_ASDA-A3_UM_EN_20240124.pdf
- Relevant locations:
  - §2.9, printed pages 2-34/2-35: DO.BRKR output and MBT1/MBT2 timing; brake supply/control sequence.
  - §3.1.4.1, printed pages 3-12/3-13: motor power connector pin assignment, brake terminals, 24 VDC brake supply, separate supply from control signals, connector variants.
  - §3.1.5, printed pages 3-24 to 3-27: A3/B3 incremental and absolute encoder pin assignments, standard/CHOGORI connector variants; battery wiring cautions.
  - §3.1.6/§3.1.7: wire selection and IP67 connector installation details.
- Evidence: A3/B3 incremental pinout identifies T+/T-, DC+5V, GND and shield; absolute encoder adds BAT+/BAT- and battery box. The manual says wire colours are reference only. Motor model-code positions identify inertia, encoder type, brake/keyway/oil-seal type, shaft diameter/connector type and special code. Brake supply is 24 VDC and should not share the control-signal supply; DO.BRKR controls brake state and MBT1/MBT2 set timing.
- Boundary: exact encoder protocol/variant, cable length, connector type, brake current and motor options must be checked for the actual full motor order code. No generic third-party pin-compatible claim is made.

## SRC-01-1026 — Siemens SINAMICS V90, SIMOTICS S-1FL6 Operating Instructions

- Publisher: Siemens AG.
- Document: A5E37208830-011, edition 08/2023.
- Official PDF: https://support.industry.siemens.com/cs/attachments/109824516/V90_PN_1FL6_op_instr_0823_en-US.pdf
- Relevant locations:
  - §2.1, printed page 32: motor rating plate and encoder types; A = incremental TTL 2500 ppr, M = absolute single-turn 21-bit, L = absolute 20-bit + 12-bit multi-turn; motor ID and brake are separate nameplate fields.
  - §2.4.1, printed page 42: MOTION-CONNECT 300 cable/connector matrix by motor inertia and power range; low-inertia 0.05–1 kW cable families include power 5CK01-..., brake 5BK02-..., incremental encoder 2CT20-..., absolute encoder 2DB20-....
  - §4.7, printed pages 135-136: brake 24 V DC, p1215 brake configuration, p1216/p1217 motor-dependent opening/closing times; brake intended for holding, not emergency stop/deceleration.
  - §12.2, printed pages 330-331: F52981 and F52985 Motor ID/firmware support conditions; the manual does not provide a complete firmware-version-to-Motor-ID compatibility matrix in these fault entries.
- Boundary: cable article-number patterns with ellipses are incomplete patterns, not orderable full numbers. Connector/cable selection must match exact motor inertia, encoder, shaft height, connector geometry, drive variant and cable length. Firmware dependency is recorded without inventing a minimum firmware release.
