# Admittance control terminology collision review

- Date: 2026-12-06
- Chapter/task: 01 基础知识与术语 / 01.01 基本概念与定义
- Terms reviewed: RBS-TERM-0027 and RBS-TERM-0055
- Decision: retain RBS-TERM-0027 as the sole active canonical term; retain RBS-TERM-0055 as a historical ID mapped to RBS-TERM-0027.

## Semantic decision

Both records have the same preferred Chinese and English names, “导纳控制 / Admittance control”, and describe the same force/torque-to-motion-reference architecture. RBS-TERM-0027 has the more general robot-environment interaction scope and a more complete definition; RBS-TERM-0055 narrows its scope to physical human–robot interaction, which is an application context of the same control principle rather than a separate control class.

The canonical definition now covers measured or estimated external force/torque, target admittance (virtual dynamics), generated motion/position/velocity reference, and execution by an inner motion controller. The alias “Force-to-motion control” is retained as a descriptive alias, not a separate standardized control category.

## Preserved neighboring concepts and relationships

- RBS-TERM-0025 Force control remains separate: direct force/torque regulation is not synonymous with force-to-motion admittance mapping.
- RBS-TERM-0026 Impedance control remains separate: the ideal port-variable causalities are dual, but controller architecture, plant capabilities and realization constraints are not interchangeable.
- RBS-TERM-0033 Bandwidth and RBS-TERM-0047 Series elastic actuator remain related implementation/performance considerations, not synonyms.
- The original 0055 outgoing relations to 0025, 0026, 0033 and 0047 have been merged into 0027.
- No incoming `related_terms` references to 0055 were found; therefore no incoming reference migration was needed.

## Source assessment

- SRC-01-0018: Keemink, van der Kooij & Stienen, “Admittance control for physical human–robot interaction,” The International Journal of Robotics Research, 37(11), 1421–1444 (2018), DOI 10.1177/0278364918768950. The SAGE publisher page says first published online 2018-04-29. The paper describes force passing through virtual dynamics to modify a motion-controller setpoint/reference; Section 3.1 explicitly notes naming variants in the literature and adopts the generic term admittance control for force-to-desired-motion relationships.
- The paper analyses the influence of force filtering, inertia compensation, phase lead, motion-loop bandwidth, virtual damping, internal flexibility, stability and passivity. Its detailed analytical treatment is limited to single-DOF, single-interface LTI systems; do not present its specific stability conclusions as universal guarantees for arbitrary multi-DOF/nonlinear/time-varying systems.
- SRC-01-0531 (Hogan 1985 Part I—Theory) remains complementary for the impedance/admittance interaction-port boundary; it is not treated as the sole direct definition of admittance control.
- SRC-01-0532 (IEEE RAS University Force Control) remains professional educational material to support the basic force/impedance/admittance distinction.
- Existing local source summary: `resources/webpages/admittance-control-keemink-2018.md`; existing source ID 0018 was updated rather than creating a duplicate source record.

## Data and relationship migration

- RBS-TERM-0027 retained as canonical; scope broadened to robotics compliance, contact interaction, physical human–robot interaction and other force-to-motion interaction tasks.
- RBS-TERM-0055 retained with its original ID, definition, scope and SRC-01-0018 provenance; status changed to “历史映射（非首选条目）” and its related-term link now points to 0027.
- Original outgoing links from 0055 (0025, 0026, 0033, 0047) are now included in canonical 0027.
- No term IDs were deleted or renumbered.

## Data verification

| Check | Result |
|---|---:|
| Terminology data rows / columns | 1,205 / 14 |
| Unique IDs | 1,205 |
| ID range | RBS-TERM-0001 through RBS-TERM-1205 |
| Historical mapping rows | 38 |
| Historical status rows | 38 |
| Active terminology rows | 1,167 |
| Active duplicate Chinese preferred-term groups | 55 |
| Active duplicate English preferred-term groups (case-sensitive) | 51 |
| Invalid source references | 0 |
| Invalid related-term references | 0 |
| Active references to legacy ID 0055 | 0 |
| Missing mapping targets | 0 |

## Evidence boundary

This is public-source review and terminology/documentation governance only. No physical robot, servo drive, force sensor, HIL or production system was tested. No claim is made that the paper's single-DOF LTI design analysis guarantees stability for a particular multi-axis robot or contact task.
