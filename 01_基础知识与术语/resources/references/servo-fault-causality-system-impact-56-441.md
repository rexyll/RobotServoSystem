# Reference notes — Servo fault causality and system impact (56.441)

Access date: 2026-12-19. References describe individual frameworks/protocol layers; the causal graph and readiness rules are an application-level model for this knowledge base, not requirements imposed by these sources.

## SRC-01-1282 — ROS 2 diagnostic_msgs: DiagnosticStatus.msg
URL: https://github.com/ros2/common_interfaces/blob/rolling/diagnostic_msgs/msg/DiagnosticStatus.msg

The message defines operation levels OK=0, WARN=1, ERROR=2, STALE=3; it also carries a name, message, hardware_id and an array of KeyValue entries. The message is a component diagnostic report. It does not define system-level root-cause inference or the policy for a particular robot.

## SRC-01-1283 — ROS diagnostic_aggregator package overview
URL: https://index.ros.org/p/diagnostic_aggregator/

The package summary describes aggregator_node listening to DiagnosticArray messages on /diagnostics and publishing aggregated messages on /diagnostics_agg. It aggregates reports from multiple sources. Aggregation is not itself a causal proof between components.

## SRC-01-1284 — ros2_control Documentation, Rolling Ridley, Release April 2026
URL: https://control.ros.org/rolling/downloads/ros2_control_rolling.pdf

Section “Hardware and Controller Errors” states that hardware read/write return_type::ERROR causes Controller Manager to stop controllers using the hardware's command/state interfaces. Controller update return_type::ERROR deactivates the respective controller or its full controller chain, after which available fallback controllers may be started. This is framework/version-specific error propagation behavior; robot-specific controllers, version, configuration and fallback contract must be checked.

## SRC-01-1285 — ROS 2 Design: Managed nodes / lifecycle
URL: https://design.ros2.org/articles/node_lifecycle.html

The design describes Unconfigured, Inactive, Active and Finalized primary states; errors can enter ErrorProcessing, whose onError callback is responsible for cleanup. External supervisory software manages primary transitions. Node lifecycle is a software component lifecycle, not a drive FSA, mechanical state or functional-safety state.

## SRC-01-1286 — Beckhoff EtherCAT Slave Controller: Section I technology and Section II register description
URLs:
https://download.beckhoff.com/download/Document/io/ethercat-development-products/ethercat_esc_datasheet_sec1_technology_2i3.pdf
https://download.beckhoff.com/download/document/io/ethercat-development-products/ethercat_esc_datasheet_sec2_registers_v3.3.pdf

The ESC documentation distinguishes AL Control (master-requested state), AL Status (actual slave application state including error and warning indications) and AL Status Code (error description). Section II notes that register/features described generically may not be available in every specific ESC; check the model-specific Section III feature table. This protocol state is separate from the drive application state machine (e.g. CiA 402).

## SRC-01-1287 — OPC Foundation: OPC UA Part 9 Alarms & Conditions
URLs:
https://reference.opcfoundation.org/specs/OPC-10000-9/4.2
https://reference.opcfoundation.org/specs/OPC-10000-9/4.3
https://reference.opcfoundation.org/specs/OPC-10000-9/4.5
https://reference.opcfoundation.org/specs/OPC-10000-9/5.5.3

The specification models Conditions as stateful instances with stable ConditionId and state-change EventIds. Acknowledge and Confirm are separate states; Confirm can represent corrective action after acknowledgement. ConditionRefresh supports resynchronizing retained current/prior condition state after a subscription starts or state synchronization is needed. This is useful design precedent for supervisory diagnostics, not a mandatory ROS/drive protocol.

## Evidence interpretation guardrails

- Diagnostic severity is not an FMEA risk priority number and not a SIL/PL rating.
- Same-cycle or same-time occurrence is correlation only unless a mechanism/dependency edge is independently evidenced.
- Do not infer causal direction from the ordering of controller log lines when clock domains, buffering or sampling cycles differ.
- Keep the raw component observations, source identity, device epoch, sequence, timestamps and causal edge evidence reference.
- The graph and required/optional readiness algorithm are local software models; no physical hardware fault injection has been performed.
