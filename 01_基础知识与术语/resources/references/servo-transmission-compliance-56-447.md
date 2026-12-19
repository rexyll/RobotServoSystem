# Reference notes — Gearbox backlash, torsional stiffness, hysteresis and servo resonance (56.447)

Access date: 2026-12-19. The mechanical parameters, accuracy statements and control features below refer to the named product families and examples. A catalog backlash or stiffness value cannot be directly generalized to another reducer, mounting structure or full robot axis.

## SRC-01-1319 — Harmonic Drive LLC: Speed Reducers for Precision Motion Control, SHD-2SH / SHD-2UH Engineering Data
URL: https://global.harmonicdrive.net/_hd/content/documents1/SHD-2UH-2SH_GearUnits.pdf

The engineering data explains a torque-torsion-angle diagram and identifies torsional stiffness as the spring constant (Nm/rad) of the gear. It describes multiple stiffness regions (K1, K2 and K3) across torque intervals and gives an example of calculating angular torsional deformation from load torque. It defines hysteresis loss from the difference between zero-load angle positions after positive and negative torque cycles. It notes that for some Harmonic Drive models nominal backlash can be zero while hysteresis loss remains nonzero. The PDF screenshot of its torsional-stiffness/hysteresis/backlash page was captured during this research (printed page 20 of the source excerpt). Component-only stiffness calculations do not include output-shaft torsion.

## SRC-01-1320 — Beckhoff: AX5000 Functional Description, Version 1.10.0 (2025-11-21), Filter / resonance considerations
URL: https://download.beckhoff.com/download/document/motion/ax5000_hw2_functional_description_en.pdf

The AX5000 documentation describes mechanical factors such as soft drive trains, natural resonances and the aging of mechanical components as influences on control quality. It explains that suitable speed/current filters may attenuate specific resonance frequencies and can allow higher loop gain than reducing overall gain to the worst mechanical condition. It discusses the cascaded position, speed and current loops and the effects of signal oscillation/noise. The searchable PDF content was checked; a screenshot attempt for the selected page was inaccessible through the screenshot endpoint.

## SRC-01-1321 — maxon: Dual loop control — a way to fight drivetrain oscillations and compensate gearbox backlash
URL: https://support.maxongroup.com/hc/en-us/article_attachments/360010514459

The paper explains how backlash and finite drivetrain stiffness can negatively affect load position control, cause chattering/hunting and excite resonant oscillation. It describes dual-loop feedback with a motor-side auxiliary encoder and a load-side main encoder, plus a gain scheduler and second-order notch filter in a specific maxon EPOS4 controller example. The load-side encoder improves direct observation of the driven load; it does not physically remove gearbox backlash or make the drivetrain rigid. The PDF first-page screenshot was captured during this research.

## SRC-01-1322 — Neugart: Precision Gearboxes and Robot Gearboxes
URLs:
- https://www.neugart.com/en-us/gearboxes/precision-gearboxes
- https://www.neugart.com/en-us/robot-gearboxes

Neugart describes backlash as angular play between gear teeth which can affect positioning accuracy and cause lag on direction reversal. It describes torsional stiffness as resistance to torque-induced elastic deformation and relates higher stiffness to better motion accuracy, responsiveness and drivetrain stability. Its precision gearbox information presents backlash, stiffness, speed and efficiency as independent product characteristics. These are manufacturer explanatory pages, not universal numerical ratings.

## SRC-01-1323 — Harmonic Drive LLC: HPG-14A-15 Precision Planetary Gearbox
URL: https://www.harmonicdrive.net/products/servo-mount-gearheads/harmonic-planetary/hpg-planetary-gearbox/14/hpg-14a-15

The product specification separately displays gear backlash, torsional stiffness K1, rated torque, average/repeated/momentary peak torque, input speed, inertia, output bearing radial/axial load and allowable moment. It is a specific HPG-14A-15 configuration; its numerical data cannot be used for other reducer ratios/sizes or brands.

## Engineering interpretation guardrails

- Backlash (lost motion), torsional elastic deflection, hysteresis loss and resonance are different mechanical/control phenomena.
- A zero-backlash product can still exhibit torsional deformation and hysteresis loss.
- Gear torsional stiffness can vary with torque; a single constant may not represent all loading regions.
- A two-inertia natural-frequency estimate is a local linear approximation for an engaged, small-signal torsional mode. It is not a frequency-response measurement or closed-loop stability proof.
- Motor and load inertia, reducer ratio and the side to which stiffness/inertia data are referred must use consistent shaft coordinates.
- Dual-loop control and notch filtering are vendor-specific examples, not universal compensation algorithms. Actual tuning requires the system's measured drivetrain dynamics and controller documentation.
- This software model does not simulate damping, backlash impact/contact, multiple distributed mechanical modes, structural resonance, actual Bode response, phase margin, or servo closed-loop stability.
