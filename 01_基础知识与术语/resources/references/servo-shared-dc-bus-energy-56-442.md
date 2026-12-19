# Reference notes — Shared DC bus, regenerative braking and cross-axis energy impact (56.442)

Access date: 2026-12-19. The vendor rules below apply only to the named product families and documentation revisions. Equations in the project report are generic energy accounting; they are not vendor-approved sizing calculations.

## SRC-01-1288 — Schneider Electric: ATV900 DC Bus Sharing Technical Note, PHA25028.06 (June 2026)
URL: https://download.se.com/files?p_Doc_Ref=PHA25028&p_File_name=ATV900-DC-Bus-Sharing-Technical-Note-EN-PHA25028-06.pdf

The note describes common-bus energy reuse when one drive is in generator/braking mode and another is in motor mode. It explicitly states that if the other drives cannot reuse all braking energy, the excess must be dissipated in a braking resistor or returned to the mains with a regenerative unit. It cautions that simultaneous fast/emergency stopping may require full braking capability from every drive, so resistor reduction based on normal cycles is not valid for that case.

For ATV900 only, the note specifies matching input voltage ranges, DC semiconductor-protection fuses, DC disconnects, input/rectifier balancing conditions, and startup sequencing. Braking resistor selection uses aggregate peak and average braking power and duty cycle across the common bus. It provides model-specific formulas and example values; do not apply these values to other drive families.

## SRC-01-1289 — Schneider Electric: Lexium 18ME Servo Drive User Guide BRU5135402_01, firmware V02.51.11 (March 2026)
URL: https://download.se.com/files?p_Doc_Ref=BRU5135402&p_enDocType=User+guide

Section 4.10 describes energy feedback into a common DC link and model-specific compatibility rules. The documented product family requires each drive to be connected to mains input, does not permit using one servo's rectifier to supply multiple other drives, disallows 220 V / 380 V input mixed common-bus connection, and gives allowed power-rating combinations. Braking resistor activation and external resistor placement depend on the selected frame/power rating and its manual. These conditions are Lexium 18ME-specific.

## SRC-01-1290 — Beckhoff: AX5000 Brake Module AX5021, Version 1.3 (2016-10-18)
URL: https://download.beckhoff.com/download/Document/motion/ax5000_brake_module_ax5021_en.pdf

Sections 2.8.1–2.8.3 describe shared DC-link energy storage, redistribution among connected devices, brake chopper operation, resistor energy/continuous-power diagnostics, and the condition where an energy-limited resistor is disabled. If other sinks cannot absorb remaining regenerative energy, DC-link voltage continues to rise and overvoltage may disable axes with Torque Off. The brake module's applicable AX5000 series/serial requirements must be checked; it is not a universal brake module.

## SRC-01-1291 — Beckhoff: AX5000 Function Description, version 1.9.1 (2023-03-23)
URL: https://download.beckhoff.com/download/document/motion/ax5000_funktionsbeschreibung_hw2_en.pdf

The ballast calculation section explicitly says its equations refer to single-axis drives and further calculations are required for multi-axis and coupled axes. It explains that motor braking returns energy to the DC link and that excess energy is limited by the permissible DC-link voltage and brake resistor. This source supports the rule that a single-axis calculation cannot be reused unchanged for coupled multi-axis systems.

## SRC-01-1292 — Kollmorgen Essentials / AKD2G: Electrical Motor Braking
URL: https://webhelp.kollmorgen.com/essentials/english/content/AKD2G-S%20Install/EN/AKD2S_install_07_16_Electrical%20motor%20braking.htm

The product documentation distinguishes dynamic drive braking and regenerative braking. It describes energy returned to bus capacitors, then the regen resistor when bus voltage reaches the activation point. For the documented drives, exceeding the configured peak/average brake power thresholds can disable the regenerative circuit; if bus voltage then exceeds the overvoltage threshold, the drive can disable its power stage and report F2006. The document says its dynamic drive braking is not part of functional safety. These thresholds and behaviors apply to the documented series and options only.

## Engineering interpretation guardrails

- Sum power on aligned windows, not unrelated per-axis maxima or averages alone.
- Compute reuse from simultaneous motoring demand; remaining regeneration requires capacitor headroom, resistor capacity, regenerative supply or another declared sink.
- Peak power, average power, pulse energy, duty cycle, thermal state and resistance range are distinct constraints.
- A common bus is also a shared fault domain. Branch isolation must be proven by DC-rated protection/isolation evidence; absent proof, do not assume the faulty branch is electrically isolated.
- The software model does not size or validate real buses, fuses, contactors, resistors, brake units, regeneration supplies or safety functions.
