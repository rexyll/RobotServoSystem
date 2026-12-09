# FRACAS terminology collision review — 2026-12-09

## Decision

RBS-TERM-0195 remains the sole active preferred term for Failure Reporting, Analysis and Corrective Action System (FRACAS). RBS-TERM-0364 is retained as a historical, non-preferred ID and maps to 0195. Do not delete or renumber either ID.

## Rationale

The two entries share the same English expansion, acronym and core closed-loop failure reporting, analysis and corrective-action meaning. Their Chinese wording and scope/source combinations do not establish separate concepts.

## Migration

- Merge relevant sources from 0364 into 0195, including IEC 60300-3-2 and MIL-HDBK-189C context, plus MIL-HDBK-2155 as a direct FRACAS management reference.
- Redirect incoming links formerly targeting 0364 to 0195: 0365, 0367, 0368, 0370, 0371 and 0507.
- Merge outgoing related terms 0331, 0338 and 0368 into 0195.
- Preserve 0364's original definition, scope and source metadata in the historical row and mapping ledger.
- Confirm no active terminology row points to 0364 after migration.

## Interpretation boundary

FRACAS is a managed process/system, not merely a database or maintenance work order. Restoration of service does not imply corrective-action effectiveness or FRACAS closure. NFF, false alarm, duplicate, intermittent failure and non-failure require explicit disposition.

## Source

MIL-HDBK-2155, Failure Reporting, Analysis and Corrective Action Taken, DLA ASSIST QuickSearch: https://quicksearch.dla.mil/qsDocDetails.aspx?ident_number=207200 (catalog status reported Active; standard full text is not reproduced here). IEC 60300-3-2:2004 is used for field dependability data collection/feedback context. No copyrighted standard text is copied.
