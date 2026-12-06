# Admittance control for physical human–robot interaction (2018)

## Bibliographic identity

- Authors: Arvid Q. L. Keemink, Herman van der Kooij, Arno H. A. Stienen.
- Journal: The International Journal of Robotics Research, 37(11), 1421–1444 (2018).
- First published online: 2018-04-29 (SAGE publisher page).
- DOI: https://doi.org/10.1177/0278364918768950
- Publisher: https://journals.sagepub.com/doi/10.1177/0278364918768950
- Institutional record: https://research.tudelft.nl/en/publications/admittance-control-for-physical-humanrobot-interaction/
- Canonical source ID: SRC-01-0018
- Accessed/rechecked: 2026-12-06

## Core technical meaning

The paper describes admittance control as a force-to-desired-motion relationship. The measured interaction force is passed through virtual model dynamics to modify a setpoint or generate a motion reference; a lower-level motion controller, commonly a velocity controller in the paper's assumed framework, tracks that reference. The physical human user is treated as a special case of the mechanical environment.

The paper's Section 3.1 notes naming variants in the literature, including position-based or velocity-based impedance control and indirect force control. It uses the generic term “admittance control” for force-to-desired-motion relationships. These variants should be documented as historical terminology, not used to collapse the separate canonical concepts of Admittance control and Impedance control.

## Design and stability considerations

The article analyzes feed-forward control, force-signal filtering, post-sensor inertia compensation, virtual damping, phase lead on the motion reference, motion-loop bandwidth, and internal robot flexibility. It discusses uncoupled, contact-transition and coupled stability, along with passivity and disturbance rejection.

Engineering records should include force-sensor location and dynamics, actuator/sensor collocation, force estimation, virtual dynamics, inner motion-loop bandwidth, sample/update rate, filters and their phase delay, saturation, mechanical compliance/backlash, and the contact environment. Virtual mass/damping/stiffness parameters alone do not characterize the implementation.

## Evidence and limitations

- Peer-reviewed research article; evidence level E1 for the control framework and the article's analyzed setup.
- The paper's detailed analytical stability/performance treatment is focused on single-degree-of-freedom, single-interface linear-time-invariant systems. Do not generalize its specific stability conclusions directly to arbitrary multi-DOF, nonlinear, multi-contact or time-varying systems.
- It is not a product certification standard or a universal parameter-setting recipe.
- Hogan (1985) SRC-01-0531 is complementary for the impedance/admittance interaction-port boundary; IEEE RAS University SRC-01-0532 is educational context, not a substitute for the peer-reviewed analysis.
- No redistribution of the article's full text is made in this local summary.
