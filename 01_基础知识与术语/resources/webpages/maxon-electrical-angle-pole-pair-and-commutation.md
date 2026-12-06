# Electrical angle and pole-pair relation — maxon source note

## Source identity

- Publisher: maxon
- Page: EPOS4: Sensors & start procedure of sinusoidal commutation
- Author: Jürgen Wagenbach
- Page date: 2025-10-03 (publisher page update date)
- Accessed: 2026-12-06
- Canonical source record: SRC-01-0032
- Official URL: https://support.maxongroup.com/hc/en-us/articles/360007984693-EPOS4-Sensors-start-procedure-of-sinusoidal-commutation
- Related motor terminology attachment: https://support.maxongroup.com/hc/en-us/article_attachments/360009580939

## Technical points checked

The manufacturer explains that sinusoidal commutation / field-oriented control requires rotor position information. One electrical revolution corresponds to 360° of mechanical rotation for a motor with one pole pair; for a motor with multiple pole pairs, one electrical revolution corresponds to 360° divided by the number of pole pairs. Thus, for a motor with (p) pole pairs, the ideal angular relationship under a consistent direction and zero reference is:

[
\theta_e = p\theta_m + \theta_0
]

The manufacturer's two-pole-pair example corresponds to 180° mechanical rotation per electrical revolution. The page also describes aligning an absolute encoder to the rotor and configuring a commutation offset for a specific EPOS4 setup.

## Engineering interpretation and limits

- (p) is the number of pole pairs, not the number of individual magnetic poles.
- (	heta_m) is mechanical rotor angle; (	heta_e) is electrical phase angle; (	heta_0) captures the chosen electrical zero/reference and calibration convention.
- When the electrical phase is used cyclically for commutation, it is commonly wrapped to one electrical period (e.g. (0) to (2\pi) rad). The unwrapped mechanical angle may remain multi-turn.
- A commutation offset is a calibration parameter mapping the feedback sensor's reported rotor position to the motor's electrical reference. It is not the electrical angle itself.
- The article is an official manufacturer explanation with an EPOS4-specific implementation example. Its parameter numbers and start procedure must not be generalized to all drives or presented as a normative standard.
- HEIDENHAIN SRC-01-0052 and Harmonic Drive SRC-01-0055 remain useful complementary sources for feedback-system and commutation interfaces; SRC-01-0032 is the direct pole-pair conversion reference used for the canonical definition.

## Local retention

This file stores bibliographic metadata and a short technical summary for traceability. The source remains the manufacturer's original page; no claim is made that a complete proprietary manual or inaccessible content has been mirrored.
