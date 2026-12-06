# Electrical angle terminology collision review

- Date: 2026-12-06
- Chapter/task: 01 基础知识与术语 / 01.01 基本概念与定义
- Terms reviewed: RBS-TERM-0070 and RBS-TERM-0105
- Decision: retain RBS-TERM-0070 as the sole active canonical term; retain RBS-TERM-0105 as a historical ID mapped to RBS-TERM-0070.

## Semantic decision

Both records use the preferred Chinese/English terms “电角度 / Electrical angle” and describe the same rotor electrical phase variable. Their definitions both express the pole-pair relation between mechanical rotor angle and electrical angle. The difference in scope and source registration is complementary context, not a different physical quantity.

The canonical definition is maintained in RBS-TERM-0070. It declares pole-pair count, mechanical angle, electrical angle, the zero/reference offset, consistent sign convention, unit convention and one-electrical-period wrapping. The formula is an ideal synchronous/permanent-magnet motor relation; practical implementations must account for encoder alignment, phase sequence, electrical zero, calibration and the drive's own conventions.

## Preserved neighboring concepts

- RBS-TERM-0069 Number of pole pairs remains separate and supplies the factor (p).
- RBS-TERM-0103 Resolver and RBS-TERM-0104 Resolver-to-digital converter remain separate sensor/interface concepts.
- RBS-TERM-0106 Commutation offset remains a distinct calibration parameter; it is not synonymous with the electrical angle.
- RBS-TERM-0108 Motor-side feedback remains a feedback-placement concept.

## Source assessment

- SRC-01-0032 (maxon EPOS4 sinusoidal commutation note) directly supports the electrical/mechanical angle relationship: one electrical revolution corresponds to (360°/p) mechanical rotation. Its absolute-encoder alignment and commutation-offset procedure is EPOS4-specific and is not generalized as a universal drive interface.
- SRC-01-0052 (HEIDENHAIN Encoders for Servo Drives, ID 208922) and SRC-01-0055 (Harmonic Drive FHA-C Engineering Data, 1018853, 11/2019 V03) remain complementary manufacturer sources for encoder feedback and commutation interfaces.
- A concise local source summary is stored at `resources/webpages/maxon-electrical-angle-pole-pair-and-commutation.md`; the existing SRC-01-0032 registration is updated rather than issuing a duplicate source ID.

## Relationship migration

- Original outgoing links from RBS-TERM-0105: RBS-TERM-0103, 0104 and 0106; these have been included in the canonical row's related-term set.
- Original incoming references to RBS-TERM-0105 were found in RBS-TERM-0103, 0104, 0106 and 0108. Each active reference now points to RBS-TERM-0070.
- RBS-TERM-0105 is retained with its original ID, definition, scope and source metadata, marked “历史映射（非首选条目）”; its related-term entry points to RBS-TERM-0070.
- No term ID was deleted or renumbered.

## Data verification

| Check | Result |
|---|---:|
| Terminology data rows / columns | 1,205 / 14 |
| Unique IDs | 1,205 |
| ID range | RBS-TERM-0001 through RBS-TERM-1205 |
| Historical mapping rows | 37 |
| Historical status rows | 37 |
| Active terminology rows | 1,168 |
| Active duplicate Chinese preferred-term groups | 56 |
| Active duplicate English preferred-term groups (case-sensitive) | 52 |
| Invalid source references | 0 |
| Invalid related-term references | 0 |
| Active references to legacy ID 0105 | 0 |
| Missing mapping targets | 0 |

The four incoming references found before migration were RBS-TERM-0103, RBS-TERM-0104, RBS-TERM-0106 and RBS-TERM-0108; all now point to RBS-TERM-0070. The 0105 history row remains present and its mapping target exists.

## Evidence boundary

This is public-source review and terminology/documentation governance only. No motor, encoder, servo drive, real robot, HIL or production system was tested. No claim is made that the maxon EPOS4 parameter or commissioning sequence applies to other vendors or products.
