# Servo feedback, brake, cable and firmware interface evidence model — 56.206

## 1. Purpose

This layer complements the 56.205 motor/drive pairing matrix. It records manufacturer-documented electrical/mechanical interface facts and configuration dependencies between a drive, motor, encoder, brake, cable and firmware. A compatible motor/drive pairing does not by itself prove cable, encoder, brake, connector or firmware compatibility.

## 2. Interface categories

- `incremental_encoder` / `absolute_encoder`: signal pins, supply, shielding, battery and connector family must be represented separately. Incremental and absolute encoder pinouts are not interchangeable.
- `encoder_type_and_motor_id`: nameplate encoder type/resolution and drive motor identification are explicit configuration constraints.
- `motor_power_cable`: cable pattern, conductor cross-section, shield, drive-side connector, motor-side connector, motor inertia range and power range are all relevant.
- `holding_brake`: brake supply, coil/terminal data, switching device, delay settings and motor brake option must be explicit. A holding brake is not automatically a safety-rated stop or emergency deceleration device.
- `firmware_motor_id_support`: firmware/Motor ID support is a compatibility dependency. If the manual identifies a dependency but does not publish exact minimum versions, do not invent a version floor.

## 3. Identity and evidence rules

1. Product family and model scope do not substitute for exact drive/motor order numbers.
2. Cable patterns such as `6FX3002-5CK01-....` are ordering families, not complete order codes.
3. Connector codes must be scoped by motor inertia, shaft height, power, encoder type, connector geometry and drive frame where the manual does so.
4. Pin assignments must preserve the manual's connector-view orientation. Wire colors are reference data only and may not override pin numbers or the actual product.
5. Delta motor model-code positions for encoder, brake/keyway/oil-seal, shaft and connector are separate option dimensions. Never infer these options from the motor family prefix alone.
6. Siemens S-1FL6 encoder types on the rating plate: A = incremental TTL 2500 ppr; M = single-turn absolute 21-bit; L = absolute 20-bit + 12-bit multi-turn. Confirm the exact nameplate and supported Motor ID.
7. Siemens V90 PN fault F52981/F52985 indicates a Motor ID support/mismatch condition described by the manufacturer. It does not prove a particular field fault root cause and does not supply an exact firmware compatibility matrix.

## 4. Initial evidence set

Seven proposed records are provided:
- Delta ASDA-A3: incremental encoder pinout; absolute encoder/battery pinout; holding-brake power/control requirements.
- Siemens V90 PN / SIMOTICS S-1FL6: encoder type and Motor ID; low-inertia power cable; holding-brake and cable configuration; firmware Motor ID support dependency.

Sources:
- SRC-01-1025: Delta ASDA-A3 Series Servo Drive User Manual, 2024-01-24, §2.9, §3.1.4, §3.1.5, printed pages 2-34/2-35, 3-12/3-24 to 3-27.
- SRC-01-1026: Siemens SINAMICS V90, SIMOTICS S-1FL6 Operating Instructions, A5E37208830-011, 08/2023, §2.1, §2.4, §4.7, §12.2, printed pages 32, 42, 135-136, 330-331.

## 5. Validation and lifecycle

All initial rows are `proposed`. Static validation checks the CSV header, unique record IDs, source registration, enum values, manufacturer/product-family scope, required evidence fields and conservative firmware rules. Static validation does not establish field wiring, insulation/EMC performance, cable length suitability, brake holding torque, dynamic load suitability, actual motor identification, firmware upgrade safety or functional safety certification.

## 6. Safety and commissioning boundary

- Verify exact drive/motor nameplates and order codes before connecting.
- Use the exact manufacturer's cable/connector tables for the drive frame, motor inertia, power, encoder type, shaft height and connector direction.
- Observe shield termination, protective earth, cable separation, bending radius and wire cross-section requirements from the applicable manual.
- Verify brake supply voltage/current, relay/suppression and timing; do not power a brake from a control-signal supply where prohibited by the manufacturer.
- Never use a holding brake as the routine deceleration device or assume it is a safety-rated brake.
- Record actual firmware identity and supported Motor ID before commissioning; do not infer support from product-family naming.
- No live wiring, power-up, motor movement, functional safety or HIL test was conducted for this task.
