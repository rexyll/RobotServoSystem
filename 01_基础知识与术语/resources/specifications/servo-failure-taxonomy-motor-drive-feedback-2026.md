# 56.200 Motor, drive and feedback failure taxonomy expansion

Date: 2026-12-09  
Status: controlled vocabulary expansion; new nodes remain `proposed` pending domain review.  
Taxonomy: `RBS-SERVO-SYMPTOM v1.1.0` and `RBS-SERVO-FAILURE v1.1.0`.

## 1. Scope and governance

This batch extends the first taxonomy snapshot with motor/electromagnetic actuator, servo drive/power electronics and feedback-chain vocabulary. It does not claim a complete FMEA, failure-rate model, product alarm coverage or field-validated diagnostic model.

The original 28 nodes remain resolvable in v1.0.0. A complete additive snapshot is published as v1.1.0 (65 nodes), preserving old references and allowing new mappings to pin the expanded version. The 37 new nodes are `proposed`, not automatically assignable to confirmed field events. Existing v1.0.0 rows are not overwritten. A future approved release must review labels, definitions, parent/child policy, assignability and migration rules before changing proposed nodes to active.

## 2. Added vocabulary

The CSV contains 37 new nodes in v1.1.0:

| Dimension | Count | Main coverage |
|---|---:|---|
| Symptom | 4 | feedback loss, invalid encoder state, DC-link undervoltage/overvoltage |
| Failure mode | 10 | motor phase/insulation/thermal/magnetic capability; drive DC link/power conversion/current regulation/thermal protection; feedback data validity/count |
| Mechanism | 12 | inter-turn short, phase open, PM demagnetization, insulation thermal aging, DC-link capacitor degradation, semiconductor thermal failure, gate-driver failure, current-sensor drift, optical scale contamination, serial data integrity, resolver excitation/sensing, cable open/short/shield |
| Cause | 7 | converter impulse stress, motor cooling restriction, input supply disturbance, regenerative energy excess, drive cooling/contamination, feedback EMI routing, connector/pin damage |
| Effect | 4 | axis inhibited, torque/current limited, position untrusted, coordinated robot motion degraded |

The new entries use the `proposed` status. The vocabulary is deliberately layered: symptoms are reported conditions; failure modes describe lost/degraded functions; mechanisms describe physical/electrical processes; causes describe contributing origins; effects describe consequences. The same observation must not be copied into multiple dimensions without a reasoned assessment.

## 3. Classification boundaries

### 3.1 Motor and insulation

- A motor thermal trip is a symptom/protection response, not proof of winding insulation breakdown.
- A winding insulation failure requires an applicable test method and acceptance criterion. IEC 60034-27-4's official scope describes recommended insulation-resistance and polarization-index procedures for completed AC/DC rotating machines rated 750 W and above; do not blindly apply its thresholds to every small servo motor.
- IEC 60034-18-41 concerns Type I partial-discharge-free converter-fed insulation systems; IEC 60034-18-42 concerns Type II partial-discharge-resistant systems expected to experience partial discharge in service. These are distinct insulation-system qualification scopes.
- PWM supply alone is not a root cause. Converter repetitive impulse stress must be supported by motor/cable/converter configuration and insulation evidence.
- PM demagnetization requires magnetic/torque-constant or inspection evidence; low torque alone is insufficient.

### 3.2 Drive and power electronics

- DC-link undervoltage/overvoltage is an observed electrical condition. It does not identify the failed upstream supply, rectifier, capacitor, regenerative path or braking element.
- Power-stage unavailable, current-regulation unavailable and thermal-protection trip are distinct functional failure modes.
- A semiconductor short/open, gate-driver failure, capacitor degradation or current-sensor drift requires component-level evidence; generic overcurrent/overvoltage alarms do not prove them.
- Regenerative energy excess is a candidate cause only when bus trends, motion profile, inertia/load and energy-dissipation capability support it.

### 3.3 Feedback and encoders

- Complete feedback signal loss is distinct from invalid position data and illegal encoder transitions.
- Optical scale contamination/damage applies only to optical encoder architectures.
- Serial data integrity errors, resolver excitation/sensing degradation and cable/shield faults are different mechanisms.
- IEC 61800-5-3 applies to safety-related Encoder(SR) claims and integration; an ordinary position encoder is not automatically a safety encoder.
- Renishaw diagnostic material supports checking signal strength, configuration, cable wear and scale contamination/damage for the named RESOLUTE system. These checks are product-specific, not universal encoder acceptance limits.

## 4. Vendor mapping sample — Rockwell Kinetix 6000

Four additional manual-verified rows are added to `servo-vendor-alarm-mapping-v1.csv`, pinned to `RBS-SERVO-SYMPTOM v1.1.0` and source SRC-01-1021:

| Code | Manual label | Taxonomy relation |
|---|---|---|
| E07 | Motor Feedback Loss | SYMPTOM.FEEDBACK.FEEDBACK_SIGNAL_LOST |
| E20 | Motor Encoder State Error / illegal transition | SYMPTOM.FEEDBACK.ENCODER_STATE_INVALID |
| E09 | Bus Undervoltage | SYMPTOM.POWER.DC_LINK_UNDERVOLTAGE |
| E10 | Bus Overvoltage | SYMPTOM.POWER.DC_LINK_OVERVOLTAGE |

The cited manual's troubleshooting table is page 135 of publication 2094-UM001M-EN-P (December 2022). E07 lists open/short/missing feedback wiring as possible causes; E20 lists shielding, routing, grounding, 5 V supply and encoder checks; E09/E10 describe bus conditions and possible supply/regeneration considerations. These are troubleshooting possibilities, not established causes for a particular event. Applicability remains limited to the Kinetix 6000 manual scope and must be checked against the exact catalog number and revision before field use.

## 5. Evidence and source traceability

- SRC-01-1016: IEC 60034-18-41:2014+A1:2019, official IEC record.
- SRC-01-1017: IEC 60034-18-42:2017+A1:2020, official IEC record.
- SRC-01-1018: IEC 60034-27-4:2018, official IEC record.
- SRC-01-1019: IEC 61800-5-1:2022, official IEC record (corrected version 2025-12).
- SRC-01-1020: IEC 61800-5-3:2021, official IEC record.
- SRC-01-1021: Rockwell Automation Kinetix 6000 Multi-axis Servo Drives User Manual, 2094-UM001M-EN-P, December 2022.
- SRC-01-1022: Renishaw RESOLUTE Functional Safety absolute optical encoder system installation guide and data sheet.

Official source URLs and scope notes are recorded in `resources/sources.md` and `resources/webpages/servo-failure-taxonomy-motor-drive-feedback-sources-2026.md`. Copyrighted standards/manuals are not reproduced.

## 6. Validation and limitations

The structural validator and GitHub Actions workflow check taxonomy identity uniqueness by scheme/version/code, allowed dimensions/statuses, source references, vendor mapping target existence and duplicate code scope. This does not prove engineering correctness, diagnostic completeness, product applicability beyond the cited manual scope, physical root cause, failure probability, safety integrity or field correlation.

No target robot/servo hardware, drive, motor, encoder, resolver, cable or field FRACAS event was available for physical inspection or fault injection. No insulation resistance/PI, surge/partial-discharge, demagnetization, DC-link ripple, current-sensor calibration, encoder signal-margin or EMC tests were performed. Do not treat this vocabulary as service instructions or safety validation.


## 7. 56.201 — Object hierarchy and cross-vendor relation layer

The asset object tree is maintained separately from failure-taxonomy parents in `servo-asset-object-hierarchy-v1.csv`. It defines a reference containment model from servo assembly to subsystem, component and subcomponent; it is not a product BOM or installed-asset inventory. Cross-vendor pairwise semantics are recorded in `servo-cross-vendor-semantic-relations-v1.csv`. The Siemens V90 F31110 / Mitsubishi MR-J5 AL.020 relation remains candidate-only because the Siemens quick-guide label does not identify the serial interface as the encoder channel. See `servo-asset-hierarchy-and-cross-vendor-mapping-v1.md` for rules and limits.
