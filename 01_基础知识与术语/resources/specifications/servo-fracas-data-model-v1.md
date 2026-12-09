# Robot Servo FRACAS Data Model v1

## 1. Purpose and scope

This specification defines a normalized, traceable event model for robot-servo failure reporting, analysis and corrective action (FRACAS). It covers servo drives, motors, encoders, brakes, bearings, transmissions, integrated joints, embedded software, control interfaces and maintenance processes. It is a project data model, not a claim of compliance certification or a replacement for IEC/ISO standards.

## 2. Core entities

| Entity | Purpose | Cardinality |
|---|---|---|
| Failure Event | Canonical incident lifecycle and asset/configuration snapshot | Root |
| Failure Item | Failed, suspected, affected, replaced or tested item | 1:N |
| Exposure Measurement | Time-windowed operating exposure or counter snapshot | 1:N |
| Maintenance Activity | Continuous work, wait, diagnosis, repair or verification segment | 1:N |
| Corrective Action | Containment, correction, prevention or design/process action | 1:N |
| Evidence | Original/derived artifact metadata and custody | 1:N |

External CMMS/EAM work orders and asset master data are referenced by stable identifiers; this model does not replicate those systems.

## 3. Event lifecycle and semantics

Event status and disposition are separate. Status describes workflow; disposition describes the investigation outcome. Supported statuses: reported, triaged, under_investigation, maintenance_in_progress, restored_pending_verification, corrective_action_open, closed, reopened, cancelled. Dispositions: confirmed_failure, intermittent_failure, no_fault_found, false_alarm, duplicate, non_failure, undetermined.

Equipment restoration, production release and FRACAS closure are distinct milestones. `available_at` is not `production_released_at`; neither implies `closed_at`. A restored asset may retain open corrective actions until effectiveness is verified.

## 4. Time and clock rules

Record occurrence, detection, acknowledgement, impact start, shutdown, verification, availability, production release and closure separately. Occurrence status is exact, estimated, interval or unknown. For interval estimates record both bounds; for unknown time record a reason. Timestamps use ISO 8601 with UTC Z or explicit offset. Preserve clock_domain, time_zone_basis, sync_status and uncertainty. Never subtract timestamps from unsynchronized controller, drive, master, acquisition host and CMMS clocks without an explicit offset/uncertainty treatment.

## 5. Exposure and maintenance accounting

Exposure records identify window_start/window_end, exposure type, value, unit, counter identity, reset/rollover status, method and uncertainty. Typical exposure types: energized hours, servo-enabled hours, motion hours, operating hours, cycles, starts/stops and power cycles.

Maintenance activities are time segments. labor_seconds measures labor effort, not equipment downtime. Concurrent diagnosis and logistics waits must not be summed as sequential downtime. Calculate downtime from the union of applicable intervals or from the defined shutdown-to-availability event interval, with an explicit policy.

## 6. Failure taxonomy and provenance

Keep symptom/alarm, failure mode, failure cause, failure mechanism, local effect, system effect and maintenance action as distinct fields. Classification values carry scheme, edition, code, label snapshot and mapping status. NFF, false alarm, intermittent failure, duplicate, non-failure and undetermined are explicit dispositions, not blank failure-mode values.

## 7. Evidence, audit and privacy

Every entity uses stable IDs, revision and referential integrity. Evidence records include URI, SHA-256 where available, media type, acquisition time/role/method, originality, chain-of-custody reference, confidentiality and retention. Store role identifiers rather than unnecessary personal data. Never store passwords, access tokens or secrets.

## 8. Safety and integration boundary

FRACAS is an analysis and management record system. It must not issue drive reset, enable, torque, motion or safety-control commands. It does not replace STO, emergency stop, protective functions or safety-rated control paths.

## 9. Compatibility and metrics

The legacy flat 53-column `servo-reliability-maintenance-event-template.csv` remains a compatibility intake only. No automatic conversion is authorized. In particular, legacy `waiting_start/end` must be manually classified as logistics, parts, administrative or other waiting before normalization.

MTTR/MRT/MART/MTTRes/MDT must carry their applicable source profile, term ID, population, start/end event definitions and inclusion/exclusion rules (see Task 56.195). ISO 14224 is used only as a data-quality/structure reference from its oil, gas and petrochemical scope; it is not represented as a robot-servo mandatory standard.

## 10. Validation and evidence limits

The accompanying fixture is entirely synthetic and uses SYN-prefixed identifiers. It is not field data and cannot support real failure-rate, MTBF, MTTR or availability estimates. The Python validator performs lightweight structural, CSV-header, ID/link and timestamp-order checks; it is not a full JSON Schema Draft 2020-12 validator.


## 11. Component object classification reference (56.202)

The operational `component_id` remains the installed asset/CMMS instance identifier. A separate optional object reference classifies its generic type:

- JSON event: `asset.component_object = {model_id, model_version, object_code}`.
- Event Register CSV and Failure Item CSV: `component_object_model_id`, `component_object_model_version`, `component_object_code`.
- The three fields are all-or-none. When populated, the exact triple must resolve to an object in the named model/version. Blank is permitted for legacy or not-yet-classified records.
- Event-level reference describes the primary affected component snapshot; each Failure Item may carry its own reference because one event can involve multiple failed, suspected, affected, replaced or tested items.
- The object reference is descriptive classification only. It does not establish root cause, failed state, replaceability, vendor equivalence or safety suitability.
- Synthetic examples use SYN-prefixed instance IDs and are not field evidence. Existing records are not automatically backfilled.

The CSV headers and JSON Schema are updated additively while keeping schema version 1.0.0 and preserving existing fields. Consumers should tolerate the new optional columns and retain blank values where classification is unknown.
