# Robot Servo FMEA/FMECA–Taxonomy Cross-Reference v1

> Status: controlled data-model specification and empty template. No project-specific FMEA/FMECA analysis rows are asserted by this file.

## 1. Purpose and standards boundary

This specification defines a traceable relation between externally managed FMEA/FMECA analysis items and the controlled classification vocabulary in `servo-failure-taxonomy-v1.csv`. It does not replace an FMEA worksheet, an engineering analysis, a risk assessment, or the FRACAS event record.

IEC 60812:2018 describes planning, performing, documenting and maintaining FMEA, including FMECA. It covers hardware, software, processes, human action and interfaces. FMECA adds a criticality-prioritization perspective; the chosen ranking method and its assumptions belong to the analysis plan. This cross-reference therefore does not prescribe a universal RPN formula or severity/occurrence/detection scale.

## 2. Separation of records

- **FMEA/FMECA item**: potential failure mode and its analysed causes/effects/controls for a defined design, process, lifecycle phase and revision. The authoritative analysis remains in its owning system/document.
- **Taxonomy node**: a reusable controlled classification concept, identified by scheme ID, scheme version and code.
- **Cross-reference row**: one assertion that one FMEA/FMECA item is associated with one taxonomy node in one classification dimension.
- **FRACAS Failure Item**: an actual reported/suspected/affected/replaced/tested item within an event. A FRACAS item may reference taxonomy nodes and an external FMEA item, but does not silently modify the FMEA baseline.

## 3. Row grain and field rules

Each CSV row represents exactly one FMEA-item-to-taxonomy-node relation. The composite external identity is `analysis_id + analysis_revision + analysis_item_id`; the relation itself has a stable `link_id`.

| Field | Rule |
|---|---|
| link_id | Unique stable relation ID; do not recycle. |
| analysis_id / analysis_revision / analysis_item_id | Exact identifiers from the authoritative FMEA/FMECA system; never fabricate a project-wide FMEA ID. |
| asset_level | Context such as component, axis, robot, cell, process or software item. |
| taxonomy_scheme_id / taxonomy_scheme_version / taxonomy_code | All three are required together and must resolve to one taxonomy row. |
| classification_dimension | Must equal the referenced taxonomy row dimension: failure_mode, mechanism, cause, effect or symptom. |
| classification_role | primary, contributing, local_effect, system_effect, task_effect or candidate. |
| relationship_status | proposed, reviewed, accepted, rejected or superseded. |
| evidence_grade | E0, E1, E2, E3 or SYNTHETIC; SYNTHETIC is never field evidence. |
| applicability_scope | Exact product/model, configuration, operating envelope, process or lifecycle scope. |
| source_reference | Stable reference to the analysis source, document revision, page/row or controlled system record. |
| reviewed_by_role / reviewed_at | Role-based review trace; do not store unnecessary personal data. |

One FMEA item may have multiple taxonomy relations in the same dimension (for example, multiple contributing causes). Represent each relation as a separate row; never comma-join codes. A candidate relation must remain `candidate` and must not be counted as an accepted classification.

## 4. Mapping and inference controls

1. A vendor alarm/fault code is an observation or product-defined diagnostic output. It is not automatically an FMEA failure mode, mechanism, cause or effect.
2. An alarm-to-taxonomy relation and an FMEA-to-taxonomy relation are separate evidence paths. Do not copy a vendor mapping into an FMEA cross-reference without analysis review.
3. Similar labels do not prove semantic equivalence. Record `candidate` or `proposed` until the function, item boundary, failure condition and applicability scope are reviewed.
4. Unknown cause/mechanism remains unassigned. Do not select the most plausible code merely to complete a row.
5. A taxonomy node version must be pinned in every relation. If a node is superseded, retain the old relation and create a reviewed replacement relation; never rewrite historical meaning silently.
6. Safety-related failure effects and risk controls require the applicable safety lifecycle and standards. This generic taxonomy/FMEA crosswalk is not a PL/SIL determination or safety validation.

## 5. Relationship to FRACAS

FMEA is prospective/design-process analysis; FRACAS captures actual event investigation and corrective-action history. When an event is confirmed to correspond to an analysed failure mode, the FRACAS Failure Item may reference the external `analysis_id`, `analysis_revision` and `analysis_item_id` through a separately governed integration field or relation table. The FMEA record is not changed merely because a FRACAS event references it.

A confirmed event can provide feedback for an FMEA revision, but the change must be reviewed, versioned and approved in the FMEA system. Preserve the event evidence and the analysis revision used at the time of the event.

## 6. Validation requirements

A validator consuming this cross-reference should check:

- unique non-empty `link_id`;
- complete external FMEA identity and taxonomy triplet;
- allowed classification dimension, role, relationship status and evidence grade;
- taxonomy scheme/version/code exists exactly once and dimension matches;
- referenced taxonomy node is assignable (normally `active`); deprecated/superseded nodes require explicit historical status;
- source_reference is non-empty for accepted/reviewed links;
- no duplicate identical relation for the same analysis revision/item and taxonomy node;
- candidate/proposed links are not counted as accepted links;
- no alarm code is stored in taxonomy_code unless it is itself a valid project taxonomy node (normally it is not).

## 7. Limitations

The accompanying CSV is intentionally header-only. No FMEA/FMECA source workbook, analysis ID, product-specific function tree, design revision or approved risk-ranking method has yet been supplied/validated. Therefore this release creates the cross-reference contract only; it does not claim a completed servo-drive DFMEA/PFMEA/FMECA or verified risk ranking.

## 8. Primary source

- IEC 60812:2018, *Failure modes and effects analysis (FMEA and FMECA)*, Edition 3.0, publication 2018-08-10. Official IEC publication page: https://webstore.iec.ch/en/publication/26359
