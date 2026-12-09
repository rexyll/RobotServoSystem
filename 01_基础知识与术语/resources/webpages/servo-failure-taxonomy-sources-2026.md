# Failure taxonomy and vendor alarm-code sources — 2026-12-09

1. **Delta ASDA-A3 User Manual**, official Delta Industrial Automation file center: https://filecenter.deltaww.com/Products/download/06/060201/Manual/DELTA_IA-ASD_ASDA-A3_UM_EN_20191217.pdf . The troubleshooting section distinguishes general, STO, communication and motion-control alarm categories. The manual's code labels and meanings are model/revision-specific; the code must not be generalized to every ASDA family.
2. **Yaskawa Sigma-7S SERVOPACK Product Manual**, official Yaskawa attachment SIEPS80000189: https://www.yaskawa.com/delegate/getAttachment?cmd=documents&documentId=SIEPS80000189&documentName=sieps80000189n_13_0.pdf . Alarm entries include code, meaning, motor stopping method and whether alarm reset is possible. Reset possibility assumes the underlying cause has been removed.
3. **Mitsubishi MR-J5 User's Manual (Troubleshooting)**, SH-030312ENG, official manual PDF: https://dl.mitsubishielectric.com/dl/fa/document/manual/servo/sh030312eng/sh030312engn.pdf . Mitsubishi official catalogue lists revision Q / publication 2026-10: https://www.mitsubishielectric.com/fa/download/search.page?c1=MR-E&kisyu=%2Fservo&mode=manual . Stop method is a distinct field from alarm meaning.
4. **Siemens SINAMICS V90 Getting Started Guide**, official Siemens support attachment 109475000: https://support.industry.siemens.com/cs/attachments/109475000/SINAMICS_V90_GSG_en-US_en-US.pdf . The quick-reference list points to the Operating Instructions for detailed fault/alarm interpretation.

Only official document metadata and short technical summaries are retained here; copyrighted manuals are not reproduced. Retrieval date: 2026-12-09. No physical fault injection or field correlation has been performed.


## 7. Code-level evidence reviewed in this batch

- Delta ASDA-A3: AL08A — Auto-tuning function - command error (§5.2.4, p.5-14). The cited section is in the official manual. This is a tuning-command condition, not evidence of hardware damage.
- Yaskawa Sigma-7S FT/EX tracking variant: A.100 — Overcurrent Detected; the manual describes overcurrent through the power transistor or heat-sink overheating (§4.2.3, printed p.4-69 onward). The manual lists possible causes separately; they are not assumed for an individual incident.
- Mitsubishi MR-J5: AL.020 — Encoder normal communication error 1; detail AL.020.1 lists multiple possible contributors including encoder cable, connector grounding, parameter settings, amplifier, encoder and environment (§1.3, p.50). No single cause is inferred.
- Siemens SINAMICS V90 / SIMOTICS S-1FL6: F7801 — Motor overcurrent; F31110 — Serial communications error (§7.2, printed p.87). The guide directs detailed interpretation to the Operating Instructions. F31110 is not automatically treated as an encoder-specific fault.
