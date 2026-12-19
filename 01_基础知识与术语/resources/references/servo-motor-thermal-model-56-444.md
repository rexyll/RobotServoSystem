# Reference notes — Servo motor thermal models, sensors and overload protection (56.444)

Access date: 2026-12-19. Product-specific thermal models, alarm thresholds, overload curves, sensor combinations and derating tables apply only to the named product family, firmware and documentation revision. Generic calculations in this repository are illustrative engineering models, not a substitute for manufacturer motor data or product qualification.

## SRC-01-1303 — Beckhoff: AX5000 Functional Description, Version 1.10.0 (2025-11-21)
URL: https://download.beckhoff.com/download/Document/motion/ax5000_hw2_functional_description_en.pdf

Section 24, "Thermal motor model", describes the calculated motor thermal utilization (P-0-0063), warning and error limits, model parameters and error reactions. For firmware v2.10 and later, it describes a more precise second-order model using separate motor and winding thermal time constants, plus speed-dependent iron-loss calculation. It requires reliable motor-specific data for current and loss calculations. It distinguishes an earlier firmware model using copper losses and a peak-current time limitation. It also notes that PTC thermistors do not provide an operating-temperature measurement; with PTC, the model uses a conservative ambient initialization, and a wait of five times a particular motor time constant after 24 V system supply shutdown is required for the specified AX5000 setup to preserve the thermal model. Do not generalize this delay to other manufacturers or firmware.

Important details checked in searchable PDF text: version 1.10.0; printed pages 130–131. PDF screenshot attempted; the screenshot endpoint reported the PDF as inaccessible, so text was checked from the parsed PDF content.

## SRC-01-1304 — Siemens: SINAMICS S210 with SIMOTICS S-1FK2 / S-1FT2 Operating Instructions, 04/2024, FW V6.3 HF3, A5E52380168B AC
URL: https://support.industry.siemens.com/cs/attachments/109827474/S210_S-1FK2_S-1FT2_op_instr_0424_en-US.pdf

The S210 documentation describes thermal motor protection using a thermal motor model. It issues a motor-overtemperature alarm before the maximum temperature is reached and switches the motor off when the calculated temperature exceeds its maximum. It instructs the user to set the converter's ambient-temperature parameter when ambient exceeds the assumed 40 °C reference. The thermal motor utilization is separately displayed in r0034. The fault/alarm tables distinguish motor overload, ambient temperature, sensor wiring and model/parameterization causes. These parameters and fault codes are specific to the documented S210 firmware and motor combinations.

The Siemens PDF screenshot endpoint was attempted but returned inaccessible; technical information was checked using searchable PDF text, including the thermal motor protection and fault/alarm sections.

## SRC-01-1305 — Yaskawa: Σ-7 Servo Technical Supplement, Revision J-50, 2026-10-01
URL: https://www.yaskawa.com/delegate/getAttachment?cmd=documents&documentId=YAI-KAEPS80000123&documentName=YAI-KAEPS80000123.pdf&documentType=Catalogs+-+Brochures+-+Flyers

The supplement provides model-specific servo motor overload protection characteristics. It states that overload detection levels are set for hot-start conditions with surrounding air at 40 °C, and the curves vary by motor family, model and speed. It explicitly warns that the overload-protection curves do not permit continuous duty at 100% or greater output; the effective torque must remain within the model's continuous duty region. Its derating sections describe reduced ratings at elevated surrounding temperature and altitude, and instruct users to satisfy both SERVOPACK and motor derating conditions. These curves and ambient conditions are not generic universal limits.

The document includes visual overload curves and supporting notes. The PDF screenshot endpoint was attempted but reported the document inaccessible; the extracted/searchable PDF content was used for the text and graph descriptions.

## SRC-01-1306 — Kollmorgen Essentials: Thermal Protective Device
URL: https://webhelp.kollmorgen.com/Essentials/English/Content/Resources/_MOTORS-Common/EN-English/MOTORS-Standard-Features/MOTORS-Thermal-Protective-Device.htm

The documentation describes a PT1000 device for a specified explosion-proof motor and an electrically isolated PTC avalanche-style thermistor for the standard AC motor version. It explicitly warns that the PTC and thermal sensors do not protect against short, heavy overloading. It also states that the servo drive must support the selected thermal device to interpret it properly, and that configured digital feedback cables can carry the sensor status into the drive. This is a vendor product option and sensor integration example, not a universal PTC/PT1000 specification.

## SRC-01-1307 — SEW-EURODRIVE: MOVITRAC advanced — Thermal motor protection, Edition 08/2025
URL: https://download.sew-eurodrive.com/download/html/33088977/en-EN/1578867418758276966283.html

The documentation lists PTC thermistors, bimetallic switches, KTY84-130, Pt1000 in the winding and Pt1000 in the stator housing. It distinguishes comprehensive and limited motor protection for different motor/sensor combinations. For some variants, a single KTY or Pt1000 measurement monitors only one winding or a limited point; the documentation warns thermal overload of other windings remains possible. It also notes that KTY/PK/PI sensors cannot be connected in series across several motors. These capabilities are motor-series and inverter dependent; do not assume sensor interchangeability or group wiring compatibility.

## SRC-01-1308 — Siemens: SINAMICS S110 List Manual, 04/2015, LH7, 6SL3097-4AP10-0BP4
URL: https://support.industry.siemens.com/cs/attachments/109476011/S110_List_Manual_LH7_0415_eng.pdf

Parameter p0611 is documented as the I²t motor-model thermal time constant. Its description defines the winding time constant using a cold stator winding loaded at motor standstill current until a temperature rise of 63% of the continuously permissible winding temperature is reached. For catalog motors, the value is automatically preassigned from the motor database and may be write-protected. The parameter applies only to listed motor types and this S110 generation; this is a product parameter example, not a universal method of deriving thermal time constants.

## Engineering interpretation guardrails

- A motor thermal utilization value is not a direct temperature measurement.
- A drive heat-sink/power-stage temperature and a motor winding temperature belong to distinct thermal objects.
- A PTC threshold switch is not a full-range analog temperature sensor and cannot be relied upon for all short-duration overload protection.
- A KTY/PT1000 point measurement only represents the physical position and coverage actually provided by the motor sensor installation.
- Continuous duty envelope, short-term peak torque, thermal overload detection time and current/drive instantaneous protection are separate constraints.
- Hot-start initial condition must be preserved or reconstructed with documented evidence. Do not reset a warm motor thermal state to zero after a controller restart.
- Thermal resistance, heat capacity, time constants, copper loss, other loss and cooling assumptions must be modelled/identified for the exact motor, mounting, orientation, cooling, ambient and speed/load range.
- The one-node calculation in this project does not qualify a motor, predict every winding/hotspot, infer insulation life, magnet or bearing temperature, or prove compliance with any safety or continuous-duty requirement.
