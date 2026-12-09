# Servo asset object hierarchy and cross-vendor semantic mapping — 56.201

## 1. Purpose and separation of concerns

This specification adds two independent layers to the existing failure-classification system:

1. **Asset object hierarchy**: what physical or logical object is being classified, from servo assembly through subsystem, component and subcomponent.
2. **Cross-vendor semantic relation**: how two native alarm mappings compare in meaning, scope and evidence.

Neither layer replaces the failure taxonomy. The taxonomy's `parent_code` remains an intra-scheme, intra-version, same-dimension classification parent. Asset containment is represented only in `servo-asset-object-hierarchy-v1.csv`.

## 2. Object hierarchy contract

- Model: `RBS-SERVO-OBJECT`, version `1.0.0`.
- Levels: 0 system; 1 subsystem; 2 component; 3+ subcomponent.
- Each object has a stable `object_code`, optional `parent_code`, definition, applicable object scope, source IDs and lifecycle status.
- Parent must exist in the same model/version and be exactly one level above. Cycles and duplicate identities are invalid.
- This is a reference vocabulary, not an equipment inventory, BOM, product structure or universal teardown. Actual products may integrate, omit, distribute or rename elements.
- A logical configuration item (firmware/parameter set) may appear as an object even though it is not a replaceable physical part.
- Safety-related status, encoder certification and product applicability are attributes/evidence to be separately registered; they are not implied by an object's name.

## 3. Included object domains

- Motor: stator, winding/insulation, rotor/permanent magnets, shaft, bearings and thermal sensing.
- Drive: rectifier, DC link/capacitors, inverter, gate driver, current/voltage sensing, braking chopper and cooling.
- Feedback: encoder, readhead, scale, resolver, Hall sensor and feedback cable.
- Brake: coil and friction interface.
- Transmission: reducer, coupling and joint output bearing.
- Interconnect: motor cable and connector.
- Control: MCU, FPGA, firmware and parameter set.

The object list is deliberately a generic reference. It must be adapted to the exact manufacturer's product architecture and parts list before maintenance, procurement or safety use.

## 4. Cross-vendor relation contract

The existing vendor mapping remains the authoritative record of each native code's manufacturer, product family, model scope, document revision and direct taxonomy target. The new pairwise relation table compares two such mapping IDs without overwriting either native record.

Allowed relations: `exact_semantic_match`, `broader_than`, `narrower_than`, `candidate_match`, `not_equivalent`, `superseded_by`.

A relation must preserve:
- source and target mapping IDs;
- normalized taxonomy scheme/version/code used as the comparison concept;
- confidence and review status;
- rationale and both source references;
- exact applicability notes.

### Initial cross-vendor candidate

Siemens SINAMICS V90 F31110 ("Serial communications error") and Mitsubishi MR-J5 AL.020 ("Encoder normal communication error 1") both currently point to the normalized encoder-communication symptom in the existing mapping table, but Siemens' quick-guide wording does not establish that the affected serial interface is the encoder channel. The pair is therefore recorded as **candidate_match / low confidence / proposed**, not as an accepted equivalence. The original Siemens mapping remains `candidate_match`; no root cause is inferred.

There are currently no accepted cross-vendor exact-equivalence pairs in this sample. More vendor manuals and exact model/firmware applicability are required before promoting any relation.

## 5. Validation

The FRACAS validator now checks:
- object hierarchy CSV header, unique object identities, legal levels/types/statuses, source registration, parent existence, one-level parent relation and cycles;
- cross-vendor relation CSV header, unique relation IDs, mapping endpoints, normalized taxonomy target/dimension and registered source IDs;
- an `accepted` relation cannot rely on a vendor mapping still marked candidate or proposed.

The checks are structural and traceability checks. They do not establish product interchangeability, identical stop behavior, identical reset policy, identical root cause, diagnostic equivalence under every firmware or safe maintenance procedures.

## 6. Source and evidence boundary

Existing source records SRC-01-1016–1022 support only the cited motor insulation, drive-system and encoder examples. Earlier product manuals SRC-01-1011–1014 support the first vendor alarm mappings. The object hierarchy is a project reference model informed by those bounded scopes, not a normative IEC component decomposition.

No physical product teardown, BOM verification, field alarm correlation, encoder safety certification assessment, HIL or root-cause investigation was performed in this task.
