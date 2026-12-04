# Rockwell Automation — Motion System Tuning Application Technique

- Document: Motion System Tuning Application Technique, publication AT005.
- PDF: https://literature.rockwellautomation.com/idc/groups/literature/documents/at/motion-at005_-en-p.pdf
- Relevant topic: Servo Loop Bandwidth; frequency response of current/torque, speed and position loops.
- Method summarized: inject a small sinusoidal command at the selected loop input; record steady-state actual feedback amplitude and phase at each frequency; compute output/input gain and phase; plot Bode response; identify the declared bandwidth criterion.
- Scope boundary: manufacturer engineering application guidance, not an ISO/IEC normative test standard. Product examples and numerical values are not universal.
- Test record should state loop, injection and measurement points, excitation amplitude, frequency sweep, load/inertia, operating point, sampling, filters, communications delay, firmware and bandwidth criterion.
- Safety: sweep amplitude and motion limits must remain within the rated and risk-assessed operating envelope; do not disable safety functions to obtain a result.
- Accessed: 2026-12-04. Link and summary retained; full vendor PDF not copied.
