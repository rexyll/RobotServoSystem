# Motor-drive compatibility source notes — 56.205

获取日期：2026-12-09。仅保存官方URL、版次、章节/页码和技术摘要；不复制受版权保护的手册全文。

## SRC-01-1023 — Delta ASDA-A3 Series Servo Drive User Manual

- Publisher: Delta Electronics.
- Revision: English edition dated 2023-03-23.
- Official PDF: https://filecenter.deltaww.com/Products/download/06/060201/Manual/DELTA_IA-ASD_ASDA-A3_UM_EN_20230323.pdf
- Relevant location: §1.3.1, printed page 1-11 (ECM-A3 low/high inertia) and page 1-12 (ECM-B3); model code explanations in §1.2.2, printed pages 1-5 to 1-7.
- Evidence: the 220 V table lists 200 W ECM-A3L-C and ECM-A3H-C model patterns against ASD-A3-0221 drive family, and 200 W ECM-B3M-C against the same drive family. It gives rated/max torque 0.64/2.24 N·m and rated/max speed 3000/6000 rpm for the listed 200 W entries.
- Boundary: the table uses coded model segments and does not establish every orderable suffix/option. Do not convert the table notation into a complete SKU. The drive type suffix/network option must be checked separately; the manual's model-code explanation warns that not all code combinations are orderable.

## SRC-01-1024 — Siemens SINAMICS V90 PN 200 V / 400 V Operating Instructions

- Publisher: Siemens AG.
- Document: A5E37208830, 04/2016.
- Official PDF: https://support.industry.siemens.com/cs/attachments/109737880/SINAMICS_V90_PN_200V_400V_OPI_en-US_en-US.pdf
- Relevant location: §2.2 device combination, printed page 30 (V90 PN 200 V low-inertia motor table); §2.6 technical data, printed page 50.
- Evidence: the 200 V table lists the 0.2 kW, 0.64 N·m, 3000 rpm SIMOTICS S-1FL6 motor pattern 1FL6032-2AF21-1A□1 / 1FL6032-2AF21-1M□1 with V90 PN drive order number 6SL3210-5FB10-2UF0; supply is 1/3-phase 200–240 VAC and drive frame size FSB.
- Boundary: □ is an optional mechanical configuration, not a literal character or a complete SKU. Motor ID values distinguish no-brake/with-brake setup IDs; the correct motor order configuration and motor ID must be checked against the actual nameplate and applicable motor documentation. No inference is made about the exact brake/shaft/connector variant.
