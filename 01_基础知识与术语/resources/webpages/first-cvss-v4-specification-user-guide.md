# FIRST CVSS v4.0 Specification and User Guide

- Official specification: https://www.first.org/cvss/v4.0/specification-document
- Official user guide: https://www.first.org/cvss/v4.0/user-guide.html
- Accessed: 2026-12-05; User Guide document version 1.2

## Core points
CVSS v4.0 defines Base, Threat, Environmental, and Supplemental metric groups. It distinguishes CVSS-B, CVSS-BT, CVSS-BE, and CVSS-BTE. Base score reflects intrinsic vulnerability severity; Threat and Environmental metrics refine the assessment. Supplemental metrics add context but do not alter the final score.

## Servo-system application
Record the exact version and vector string. Evaluate reachability, exploitation evidence, operational criticality, integrity of motion commands and feedback, and physical/safety consequences. Safety Supplemental data is optional; absence of a Safety value is not evidence of no safety impact.

## Boundary
CVSS severity is not a substitute for a site-specific risk assessment or machinery/function-safety analysis.
