# Robot Servo Failure Taxonomy and Vendor Alarm Mapping — 56.197

> Status: in progress. This is a versioned project taxonomy proposal, not a normative industry classification.

## 1. Objective

Establish a consistent failure-classification vocabulary for robot servo assets and a traceable mapping layer for vendor alarm/fault codes. Preserve vendor terminology and exact product applicability; do not infer physical root cause from an alarm label alone.

## 2. Orthogonal classification dimensions

A single incident may carry multiple linked classifications. These dimensions must not be collapsed into one flat fault code:

1. **Observed symptom** — what the operator, controller or monitoring system observed (e.g. no motion, following error, intermittent feedback, abnormal noise, overheating).
2. **Vendor alarm/fault** — exact native code, display string, severity, stop behavior and manual-defined reset policy for the exact product/firmware.
3. **Functional failure mode** — how the item failed to perform its required function (e.g. torque not produced, position feedback unavailable, brake fails to release, transmission loses torque transfer).
4. **Failure mechanism** — physical/software process producing the failure (e.g. insulation breakdown, semiconductor short, connector fretting, bearing race fatigue, encoder signal corruption, memory corruption).
5. **Failure cause** — why the mechanism occurred (design, manufacturing, supplier, installation, configuration, environment, operation, maintenance, external supply, software change or unknown).
6. **Effects** — local component effect, axis/robot system effect, mission/process impact and separately assessed safety consequence.
7. **Disposition** — confirmed failure, intermittent failure, NFF, false alarm, duplicate, non-failure or undetermined (linked to FRACAS 56.196).

## 3. Proposed component domains

- Motor electromagnetic and thermal system: winding, insulation, magnet, rotor/stator, shaft, thermal sensor.
- Drive power conversion: rectifier, DC link, inverter, power semiconductor, gate driver, current/voltage sensing, braking/regeneration.
- Feedback and sensing: encoder, resolver, scale, Hall sensor, temperature/current/force sensor, signal conditioning.
- Brake and holding system: brake coil, friction interface, release circuit, feedback switch.
- Mechanical transmission: reducer/gearbox, bearing, coupling, spline, belt, screw, linear guide, joint output.
- Wiring and interfaces: motor cable, encoder cable, connector, shield/ground, fieldbus, synchronization.
- Embedded control/software: MCU/FPGA, firmware, parameter set, control loop, state machine, watchdog and nonvolatile storage.
- Cooling and environment: fan, liquid cooling, thermal path, contamination, moisture, vibration and shock.

This is a project coverage list; taxonomy leaves must be added only with a clear definition, parent, applicability and evidence.

## 4. Code and identifier policy

Use stable project identifiers independent of vendor alarm codes. Each classification record contains scheme_id, scheme_version, code, parent_code, preferred label, definition, applicable object levels, inclusion/exclusion notes, status and source references. Never recycle retired identifiers; superseded nodes remain resolvable.

A vendor-code mapping row must include manufacturer, product family, exact model range, hardware/firmware applicability, native code string, manual/document ID and revision, page/section, original vendor label, vendor severity/stop behavior, mapping relation, target project code, rationale, confidence and review status. Preserve leading zeros, punctuation and case of native codes.

## 5. Mapping relationship and confidence

Allowed relations: exact_semantic_match, broader_than, narrower_than, candidate_match, not_mappable, superseded_by. A vendor alarm often indicates a detected condition or protection response, not a proven failure mode, mechanism or cause. Therefore many codes should map only to a symptom/condition family or remain candidate_match until event evidence is reviewed.

Confidence is evidence-based: verified_by_manual means only that the vendor code meaning and applicability were verified in the cited manual; it does not verify a physical root cause. engineering_reviewed and field_correlated require separately documented evidence. No synthetic mapping is represented as field-correlated.

## 6. Initial official-manual evidence set

- Delta ASDA-A3 User Manual, official Delta file center, document revision dated 2019-12-17. Its troubleshooting chapter distinguishes general, STO, communication and motion-control alarm groups; code strings such as AL001 and AL009 must retain their exact manual context.
- Yaskawa Sigma-7S SERVOPACK manual, official Yaskawa document attachment SIEPS80000189. Alarm tables include alarm number, meaning, motor stopping method and reset possibility. These columns are separate semantics.
- Mitsubishi MR-J5 User's Manual (Troubleshooting), SH-030312ENG, official Mitsubishi download catalogue lists revision Q / publication 2026-10. Alarm/warning lists include stop-method semantics; preserve amplifier type and revision.
- Siemens SINAMICS V90 Getting Started Guide, official Siemens support attachment 109475000. It provides a quick-reference fault list and explicitly directs detailed interpretation to Operating Instructions.

The first mapping batch should be a source-indexed sample, not a complete code database. Before adding a code, capture exact code spelling, manual edition/revision, supported drive variant, firmware applicability if stated, page/section and whether the source describes alarm, warning, fault or stop action.

## 7. Relationship to FMEA/FMECA and FRACAS

FMEA/FMECA records potential failure modes, effects, causes and risk ranking before or independent of a specific event. FRACAS records actual reported events, investigation evidence, disposition and corrective-action lifecycle. A FRACAS failure item may reference one or more taxonomy nodes and one or more FMEA rows, but an alarm code must not automatically create an FMEA failure mode or confirmed event.

## 8. Safety boundary

Vendor alarm reset permissions and motor stopping descriptions are descriptive data only. This taxonomy must never be used as an instruction to reset, enable or move a drive. Stop behavior and safety functions are model-specific; STO/SS1 and other safety-related functions must be assessed from the applicable safety manual and system design, not inferred from ordinary alarm tables.

## 9. Next implementation steps

1. Define the first controlled taxonomy leaves and exclusion rules.
2. Populate the vendor-code source matrix for Delta ASDA-A3, Yaskawa Sigma-7, Mitsubishi MR-J5 and Siemens SINAMICS V90.
3. Review ambiguous alarm-to-taxonomy links with explicit confidence and unresolved status.
4. Link taxonomy IDs to the FRACAS 56.196 Failure Item schema and FMEA/FMECA records.
5. Add regression checks for duplicate codes within the same exact product/revision scope, dangling taxonomy references and untraceable mappings.


## 10. First controlled symptom nodes and sample mappings

The initial controlled scheme is RBS-SERVO-SYMPTOM v1.0.0. It deliberately starts with observable conditions rather than root-cause codes:

- SYMPTOM.TUNING.COMMAND_REJECTED
- SYMPTOM.POWER.OVERCURRENT_OR_HEATSINK_TEMP
- SYMPTOM.FEEDBACK.ENCODER_COMMUNICATION_ERROR
- SYMPTOM.MOTOR.OVERCURRENT_DETECTED

Initial source-indexed examples are recorded in servo-vendor-alarm-mapping-v1.csv: Delta ASDA-A3 AL08A; Yaskawa Sigma-7S FT/EX tracking variant A.100; Mitsubishi MR-J5 AL.020; Siemens SINAMICS V90 F7801 and F31110. The Yaskawa mapping is explicitly restricted to the named FT/EX model designation. Siemens F31110 is only a candidate relation to feedback communication and must not be treated as an encoder-specific fault. These examples are manual-verified code descriptions only; no field root cause has been confirmed.


## 11. Controlled classification dimensions and initial engineering taxonomy

The taxonomy register now carries an explicit `classification_dimension` field. Four orthogonal dimensions are introduced under RBS-SERVO-FAILURE v1.0.0: `failure_mode`, `mechanism`, `cause` and `effect`. The original RBS-SERVO-SYMPTOM nodes remain in their separate scheme and are not renumbered.

Initial engineering-draft nodes cover:
- Failure modes: motor no torque, torque deviation, position feedback unavailable, brake fails to release, transmission torque path lost, bearing rotation degraded.
- Mechanisms: insulation dielectric breakdown, power semiconductor short/open, encoder signal corruption, bearing raceway fatigue, gear tooth wear/fatigue, connector fretting/contact degradation, software state/memory corruption.
- Causes: design margin/architecture, manufacturing process/defect, installation wiring/alignment, configuration/parameter/firmware, environmental stress, operating overload/duty, maintenance intervention.
- Effects: component function loss, axis motion unavailable, robot performance degraded, production interrupted.

These are controlled vocabulary candidates, not assertions that any specific event has experienced the mechanism or cause. Each FRACAS Failure Item may link to zero or one current code per dimension in the initial CSV design; if multiple causes or mechanisms are needed, create separate linked classification-assessment records rather than comma-separated codes. The code must always be accompanied by scheme ID and version to preserve interpretation across future revisions.

## 12. FRACAS Failure Item integration

The FRACAS Failure Item schema and CSV template now expose separate scheme/version/code fields for symptom, failure mode, failure cause and failure mechanism. The fields remain optional: unknown or unconfirmed classifications must stay empty and be explained through investigation/disposition, not guessed from the vendor alarm. Effect descriptions remain separate local/system effect text fields. A later schema revision may add an explicit multi-valued classification-assessment relation if event evidence demonstrates the need.

## 13. Classification governance and evidence status

- `proposed`: candidate term awaiting review.
- `active`: approved for controlled project use.
- `deprecated`: retained for historical lookup, not for new assignments.
- `retired`: no longer assignable; identifier remains resolvable.
- Every assigned code records the taxonomy scheme and version.
- Vendor mapping verification is scoped to manual meaning and exact applicability; it does not validate physical failure mechanism/cause.
- Root cause should remain `unknown` or unassigned until supported by documented evidence and engineering review.

 
## 14. FMEA/FMECA cross-reference contract

The companion `servo-fmea-taxonomy-link-v1.md` and `servo-fmea-taxonomy-link-v1.csv` define the controlled association between external FMEA/FMECA analysis items and taxonomy nodes. The CSV is intentionally header-only until an authoritative analysis source, revision and item identifiers are available.

Each relation pins scheme ID, version, dimension and code. Multiple causes/mechanisms are separate rows; unknowns remain unassigned. Vendor alarm mappings are not copied into FMEA records without an engineering review. FMEA/FMECA is prospective analysis, while FRACAS records actual events; event-to-analysis references must preserve the analysis revision and must not silently mutate it.

Source basis: SRC-01-1015 (IEC 60812:2018). The standard's generic scope does not itself establish a robot-specific safety case, PL/SIL result or universal RPN formula.

 
## 15. Automated consistency checks

`resources/tools/validate_servo_fracas_v1.py` now checks the taxonomy register's unique scheme/version/code identities, allowed dimensions and statuses, parent references, and source registration. It checks vendor mapping IDs, exact product/document/code scope uniqueness, source registration and taxonomy targets. It also checks FMEA cross-reference identities, taxonomy dimension compatibility, allowed relationship/evidence values and duplicate relations, plus optional taxonomy triplets in FRACAS Failure Items.

The GitHub Actions workflow `.github/workflows/servo-fracas-taxonomy-validation.yml` runs this standard-library validator on relevant pushes and pull requests. A passing structural check establishes referential and schema consistency only; it does not establish manual correctness beyond cited source review, physical root cause, field correlation, FMEA adequacy, risk acceptability or equipment validation.

 
## 16. Additive v1.1.0 snapshot — motor, drive and feedback (56.200)

The initial 28-node v1.0.0 snapshot remains unchanged and resolvable. The additive expansion is published as a complete 65-node v1.1.0 snapshot: the 28 existing nodes are copied unchanged into v1.1.0 and 37 new proposed nodes are added. This avoids silently changing the meaning of the original version and allows mappings to pin the new snapshot explicitly.

The 37 new nodes cover four additional symptoms, ten failure modes, twelve mechanisms, seven causes and four effects. New nodes remain `proposed` until a domain review approves definitions, scope, evidence requirements and assignability. Four Rockwell Kinetix 6000 manual-verified mappings (E07, E20, E09, E10) target symptom nodes in v1.1.0. They are scoped to the cited manual and do not establish event root causes.

Detailed rationale and exclusions: `servo-failure-taxonomy-motor-drive-feedback-2026.md`. Sources: SRC-01-1016 through SRC-01-1022. Structural CI validates versioned identities and references only; it does not approve proposed nodes or certify field applicability.
