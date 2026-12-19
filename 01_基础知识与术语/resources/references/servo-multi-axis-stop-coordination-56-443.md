# Reference notes — Multi-axis stop coordination, power loss and mechanical holding brake (56.443)

Access date: 2026-12-19. The product behaviors below apply only to the stated device families, document revisions and options. This project summarizes concepts and state distinctions; it does not reproduce safety standards, certify a safety function, size a brake or prescribe physical commissioning steps.

## SRC-01-1293 — SICK: Drive safety functions according to IEC 61800-5-2
URL: https://www.sick.com/us/en/safe-motion-drive-safety-functions/s/safe-motion-drive-safety-functions

The overview describes SS1 as a controlled stop followed by STO. Depending on configuration and safety considerations, SBC can be triggered before STO. It distinguishes SS2 from SS1 and notes SS2 is not suitable for emergency-stop functions. This is a vendor overview, not the normative text of IEC 61800-5-2.

## SRC-01-1294 — Beckhoff: AX5000 motor brake control
URL: https://infosys.beckhoff.com/content/1033/ax5000_function_doku_hw2/3274549899.html

The AX5000 description illustrates the drive-specific relationship between enable, drive control, holding-brake output, standstill detection, and drive-on/drive-off delay parameters. It describes maintaining zero-speed control while the brake is switched, and warns that gravity-loaded axes may require weight counterbalance. These timing parameters are product-specific and must not be copied to other drives.

## SRC-01-1295 — Beckhoff: AX5000 power supply and safe system stop in the event of power failure
URL: https://infosys.beckhoff.com/content/1033/ax5000_usermanual/13129548427.html

The AX5000 documentation describes two 24 V DC supply channels, allowing control electronics and brake control/periphery to be supplied separately. Its power-failure discussion warns that axes can run out uncontrolled and describes buffering the control-electronics supply via an Industrial PC UPS until the axes have been stopped. The manual is an architecture example, not proof that a UPS maintains motor power or DC-link braking energy in another system.

## SRC-01-1296 — Beckhoff: AX5000 drive functions, quick stop and emergency stop
URL: https://infosys.beckhoff.com/content/1033/ax5000_usermanual/13129569803.html

The AX5000 manual identifies quick-stop and emergency-stop ramps and states that whole-system braking energy balance must be considered. Maximum deceleration is affected by mechanical and electrical limits; regenerative energy first charges the DC link and then is absorbed by internal/external brake resistors when the link reaches its limit. The manual warns that parameterized stop ramps must be validated against the actual system. This is a product-specific description and not a generic stop profile.

## SRC-01-1297 — Festo: CMMT-AS-...-S3 product description, Advanced Safety manual, document 8225882, 2025-08
URL: https://media.festo.com/assets/attachment-files/8200e1046dc34c4d0bfd758c58ad710696c406b96145241bac16e34617db470248526ff0bb6fb274b0e7dca4e1a1e142ddf33ec851fc2909d77be4d2d87863d2/CMMT-AS-_-S3_manual_2025-08_8225884g1.pdf

Sections 4.9.5–4.9.7 describe STO, SBC and SS1 for this drive family. SS1 can be configured as SS1-t or SS1-r, with different time/ramp monitoring. The manual describes SS1 → STO, or SS1 → SBC → STO where the joint STO+SBC option is configured. It also specifies that SBC is intended for external/holding brakes that engage in the de-energized state, and includes brake status/channel diagnostics. A screenshot of the SS1 section was captured during research (PDF page 99). This manual does not establish that any other model supports the same safety functions or safety ratings.

## SRC-01-1298 — Siemens: SINAMICS G120 / G120D Function Manual, FW 3.2, 08/2011, A5E01137279B AD
URL: https://support.industry.siemens.com/cs/attachments/52614597/Function_Manual_en-US.pdf

Section 6.8 distinguishes motor holding-brake behavior and different OFF commands. It warns that optional motor holding brakes are not designed for normal operating braking and are limited in the number of emergency-braking operations/motor revolutions with the brake closed. It also describes establishing torque before applying the holding brake and timing release appropriately. Parameters and command semantics are specific to the documented G120 generation and firmware; this is an older revision.

## SRC-01-1299 — Siemens: SINAMICS S120 Function Manual, firmware 4.6 (FH1), 01/2013, 6SL3097-4AB00-0BP3
URL: https://support.industry.siemens.com/cs/attachments/68042590/FH1_012012_eng_en-US.pdf

Section 4.10 describes Vdc_min control / kinetic buffering: during a power failure, motor kinetic energy can support the DC-link voltage temporarily and motor speed decreases; when power returns the controller deactivates, and if power does not return the DC link eventually collapses when kinetic energy is exhausted. It also notes that the line contactor must not disconnect if power recovery is expected and gives UPS as an example for the contactor supply. This is a product-specific, version-specific drive feature, not an assurance of arbitrary system ride-through. The Siemens PDF screenshot endpoint was inaccessible during this research; technical detail was checked in the searchable manual text.

## SRC-01-1300 — Delta: ASDA-A3 Series Servo Drive User Manual, DELTA_IA-ASD_ASDA-A3_UM_EN_20240124
URL: https://filecenter.deltaww.com/Products/download/06/060201/Manual/DELTA_IA-ASD_ASDA-A3_UM_EN_20240124.pdf

Section 2.9 describes Z-axis brake use and the DO.BRKR signal state for this product family, including MBT1/MBT2 brake delay settings and speed-related behavior. The manual's brake signal controls a solenoid brake circuit; model-specific output polarity, timing, wiring and motor data must be checked in the applicable manual and drive revision. It is an installation/user manual example, not a universal brake-control timing standard. PDF screenshot endpoint was inaccessible during this research; relevant text was checked in the searchable manual.

## SRC-01-1301 — Beckhoff: AX5000 Functional Description, version 1.10.0, 2025-11-21
URL: https://download.beckhoff.com/download/Document/motion/ax5000_hw2_functional_description_en.pdf

Section 15 describes the motor brake configuration. It distinguishes Standard holding brake (engages at standstill) from Holding brake: Emergency brake (can engage on a rotating axis after an error), while warning that engagement during motion can cause increased wear and premature failure. It states that Beckhoff servomotor holding brakes are generally not designed for service braking and that an additional suitable service brake may be required for the application. This warning is specific to the referenced family and does not substitute for a brake manufacturer's ratings. PDF screenshot endpoint was inaccessible during this research; relevant text was checked in the searchable manual.

## SRC-01-1302 — Beckhoff: AX5000 System Manual, version 3.2.3, 2023-09-29
URL: https://download.beckhoff.com/download/document/motion/ax5000_system_manual_hw2_en.pdf

Section 8.7.6 / 8.8.5 describes the two-channel 24 V DC supply arrangement, separate supply possibilities for control electronics and brake control, and UPS buffering of control supply during a mains failure. The manual also stresses that electronic devices are not inherently fail-safe and the machine builder must ensure the system reaches an appropriate state. These are architecture and responsibility statements for the AX5000 product system. PDF screenshot endpoint was inaccessible during this research; corresponding HTML content was independently checked in the AX5000 user manual.

## Engineering interpretation guardrails

- A mains power failure, DC-link undervoltage, control-supply failure, brake-supply failure, network loss and controller restart are distinct events.
- A control UPS can support control electronics only within its actual load and runtime design; do not infer that it powers the servo DC link or brake resistor.
- A validated kinetic-buffering function is temporary and consumes stored motor kinetic energy; it is not an unlimited source of stopping energy.
- STO removes torque-producing energy; it is not itself a controlled deceleration.
- SS1, SBC and STO are distinct safety sub-functions. The safety behavior depends on the exact drive, option, safety wiring, parameter set, encoder feedback, diagnostics and application validation.
- Static holding brakes are not automatically rated for dynamic service braking or repeated emergency stops.
- A brake command is not physical closure evidence. A stale or unavailable feedback must remain unknown.
- Group STOPPED and load HELD are independent state dimensions.
- Multi-axis stop evidence must share the stop request identity, operation epoch and sample window. Missing/stale axes or controller restarts invalidate group confirmation.
- This software model does not calculate stopping distance, torque, thermal loading, safe brake performance, SIL/PL, real UPS runtime, DC-link ride-through or actual physical motion.
