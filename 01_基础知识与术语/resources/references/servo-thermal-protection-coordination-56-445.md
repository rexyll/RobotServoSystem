# Reference notes — Thermal derating, overload trip, cooldown recovery and reset coordination (56.445)

Access date: 2026-12-19. The thresholds, fault codes, derating responses, hysteresis and recovery behaviors below are specific to the named drive/motor families, firmware and configuration. They are examples for understanding distinctions, not portable parameter values.

## SRC-01-1309 — Beckhoff: AX5000 parameter description, IDN P-0-0062 and P-0-0063
URL: https://infosys.beckhoff.com/content/1033/ax5000_function_doku_hw2/3300951051.html

The P-0-0062 thermal motor model includes two time constants, a partial-fraction factor, a warning limit, an error limit and a configurable error reaction. On reaching the warning limit, a diagnostic warning can be read and the user can respond, for example by automated load adjustment. On reaching the error limit, the documented reaction options include disabling the motor model/no calculation, generating FD17 with the configured error-level reaction (shutdown), or reducing current to the motor's S1 characteristic. P-0-0063 reports thermal motor utilization as a percentage. These behaviors apply to AX5000.

## SRC-01-1310 — Siemens: SINAMICS S210 with SIMOTICS S-1FK2 / S-1FT2 Operating Instructions, 04/2024, FW V6.3 HF3, A5E52380168B AC
URL: https://support.industry.siemens.com/cs/attachments/109827474/S210_S-1FK2_S-1FT2_op_instr_0424_en-US.pdf

The thermal motor protection section describes a calculated motor temperature model and an alarm before maximum temperature. The fault/alarm table lists A07012 "Drive: Motor temperature model overtemperature" with 2 K hysteresis, and F07011 "Drive: Motor overtemperature" with an OFF2 response. F07011 causes include high calculated motor temperature, ambient temperature too high and sensor wire break. The alarm/fault diagnostic values can distinguish temperature model 1 (I2t), model 3, encoder temperature and additional motor overload protection. r0034 shows thermal motor utilization, and p0613 sets the ambient temperature used by the model. These details are specific to this S210 manual and covered firmware/motor combinations.

## SRC-01-1311 — Yaskawa: Σ-7-Series AC Servo Drive / Rotary Servomotor Product Manual, 2026 revision
URL: https://www.yaskawa.com/delegate/getAttachment?cmd=documents&documentId=SIEPS80000136&documentName=sieps80000136k_13_0.pdf

Section 4.2.5 describes servo motor overload protection characteristics. The overload detection level is configured for hot-start conditions and 40 °C surrounding air. Detection time varies according to torque reference and motor speed. The manual explicitly warns that these overload curves do not mean continuous duty at or above 100% output is permitted; effective torque must remain in the model-specific continuous duty zone. Curves and conditions must not be generalized to other motors/drives.

## SRC-01-1312 — Yaskawa: Σ-7S SERVOPACK Product Manual, Section 5.15.2 — Detection Timing for Overload Alarms (A.720)
URL: https://www.yaskawa.com/delegate/getAttachment?cmd=documents&documentId=SIEPS80000126&documentName=sieps80000126w_25_0.pdf

The manual describes Pn52C (Base Current Derating at Motor Overload Detection) as a setting that changes the overload alarm detection level so that A.720 Continuous Overload can be detected earlier when motor heat dissipation is insufficient. The parameter is model-specific, has a documented range/default and becomes effective after restart. The manual references separate motor torque/speed and heat-dissipation conditions. It is an example of modifying overload alarm detection behavior, not a universal linear thermal current limit.

## SRC-01-1313 — Beckhoff: AX5000 Diagnostic Messages — ED00 Motor over-temperature
URL: https://infosys.beckhoff.com/content/1033/ax5000_diag_messages/8875742603.html

The ED00 diagnostic entry classifies the motor over-temperature pre-warning as a warning/information message and indicates that no reset is required for the warning itself. It warns that if the motor exceeds the configured S-0-0204 value, the drive switches off with FD07. This illustrates why a warning clear/reset policy and an actual over-temperature fault reaction must remain separate. These codes apply to AX5000.

## Engineering interpretation guardrails

- WARNING, DERATED, TRIPPED_LATCHED, COOLING_RECOVERY, RESET_ELIGIBLE and reset-completed feedback are distinct states.
- Thermal utilization percentage does not imply a universal current- or torque-derating percentage.
- Current-limit scaling must come from the motor/drive manufacturer's applicable curve or validated application profile, including the exact motor, drive, firmware, speed, ambient and cooling conditions.
- Motor and drive thermal states may have different limits and distinct reactions.
- Acknowledge records that a fault event was noticed; it does not clear the thermal cause or automatically release a trip latch.
- Recovery should use hysteresis and an evidenced dwell condition; the thresholds and durations are product/application-specific.
- A controller restart, stale sample or asset/configuration mismatch must not clear or reinitialize a previously latched over-temperature state as if it were cool.
- Reset-eligible is not reset-completed, and reset-completed feedback is not an enable or motion authorization.
- The software state machine sends no command to a real drive and cannot certify protection, cooling, thermal design or safe operation.
