# Reference notes — Servo motor / gearbox combined torque-speed envelope (56.446)

Access date: 2026-12-19. Motor curves and gearbox ratings below apply to their exact motor, reducer, drive, firmware, cooling, lubrication and mounting conditions. Values shown on a product page are model-specific examples, not interchangeable industry limits.

## SRC-01-1314 — Yaskawa: Σ-7-Series AC Servo Drive, 400 V-input power product manual
URL: https://www.yaskawa.com/delegate/getAttachment?cmd=documents&documentId=SIEPS80000186&documentName=SIEPS80000186.pdf&documentType=Manuals+-+User+Guides

The Σ-7 motor speed-torque characteristic section identifies rated torque as continuous allowable torque under stated surrounding-air and heat-sink conditions, and provides model-specific motor speed-torque curves. The manual also states that a holding brake cannot be used to stop the servomotor. The curves and conditions are applicable to the named series/motor combination.

## SRC-01-1315 — Beckhoff: AX5000 Functional Description, Version 1.9.1 — Field weakening
URL: https://download.beckhoff.com/download/Document/motion/ax5000_functional_description_hw2_en.pdf

The field-weakening section (available from AX5000 firmware v2.12) explains that servo motors can be operated above nominal speed through magnetic-field manipulation, but maximum adjustable torque decreases as speed rises. It distinguishes synchronous and asynchronous motor field-weakening behavior and warns that incorrect commutation-angle/function settings adversely affect performance and can shorten service life. These statements apply to the documented AX5000 function and supported firmware.

## SRC-01-1316 — Neugart: Gear reducer selection / Tec Data Finder
URL: https://www.neugart.com/en-us/gear-reducer-manufacturers

Neugart's selection workflow uses output torque, output speed, ratio and cycle/load requirements as inputs; technical comparison includes torque capacity, backlash, efficiency and speed limits. This supports treating the gearbox envelope as multiple independent constraints rather than a single rated torque number. The page describes the manufacturer's online selector and does not define a cross-brand rating standard.

## SRC-01-1317 — Harmonic Drive LLC: SHG-25-120-2SH Simplicity Gear Unit
URL: https://www.harmonicdrive.net/products/gear-units/simplicity-gear-units/shg-2sh/shg-25-120-2sh

The product page presents distinct performance data fields including Rated Torque L10, Limit for Average Torque, Limit for Repeated Peak Torque, Limit for Momentary Peak Torque, Average Input Speed, standard accuracy and torsional stiffness. The page is a specific SHG 25, 120:1 model example. Its numerical ratings must not be used for other sizes, ratios, manufacturers or reducer technologies.

## SRC-01-1318 — maxon Support: Gears — Self-locking or back-drivability
URL: https://support.maxongroup.com/hc/en-us/articles/5881942527132-Gears-Self-locking-or-back-drivability

The note defines back-drivability as a dynamic condition and explains that reverse drive behavior depends on gear design, ratio, tooth geometry, friction, mechanical play, gear efficiency, lubrication viscosity/temperature and motor friction/cogging. The ability to be dynamically back-driven is not a proof of self-locking or static load holding.

## Engineering interpretation guardrails

- Motor continuous torque is a speed-dependent envelope, not a single constant independent of speed.
- The intermittent motor zone requires an applicable manufacturer time/duty budget; do not infer a generic peak duration.
- Gearbox rated/L10 torque, average torque limit, repeated peak torque, momentary peak torque, max input speed and average input speed are different constraints.
- The average torque metric used for comparison must match the manufacturer's definition; the software model requires it to be explicitly selected.
- Motoring and back-driving have different power-flow direction and may have different efficiencies; use product data for the applicable region/direction.
- Above nominal motor speed, field-weakening behavior and torque reduction depend on motor, drive, firmware and parameterization.
- The project model interpolates only within supplied motor curve data; it does not extrapolate beyond curve endpoints.
- This model does not calculate gear life, tooth/contact fatigue, bearing load, bending moments, backlash, torsional resonance, lubrication aging, thermal capacity, noise or vibration.
- The model output is a software evidence check, not a product selection approval or physical motor/gearbox qualification.
