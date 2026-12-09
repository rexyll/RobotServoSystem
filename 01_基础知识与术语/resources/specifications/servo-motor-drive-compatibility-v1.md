# Servo motor-drive compatibility evidence model — 56.205

## 1. Purpose and boundary

This model records manufacturer-published motor/drive combinations without treating similar rated power, current, voltage or connector appearance as proof of compatibility. A row is an evidence-backed pairing assertion within a declared document revision and applicability scope. It is not a purchasing approval, commissioning instruction, safety approval, substitute/repair declaration or proof of operation on a project machine.

## 2. Compatibility classes

- manufacturer_confirmed_pairing: the manufacturer explicitly lists the drive and motor combination in an official combination table or ordering guide. Any placeholders and options remain explicit.
- conditional_pairing: the manufacturer lists a combination but the pairing is bounded by voltage, phase, inertia class, power, speed, firmware, control interface, environmental or other stated conditions; unresolved suffixes/options remain visible.
- optional_configuration: the pairing is established, while brake, encoder, shaft, connector, cable or mechanical option selection remains a separate configuration dimension.
- inferred_candidate: engineering inference only (for example matching rated power/current); must remain proposed/low-confidence and cannot be described as compatible or approved.

The class describes the nature of the claim; review_status independently records the project's review lifecycle.

## 3. Identity and option rules

1. Drive family, drive model pattern and exact drive order code are separate fields.
2. Motor family, motor model pattern and exact motor order code are separate fields.
3. Wildcards/placeholders such as Delta option-code positions and Siemens □ are preserved verbatim or clearly represented as unresolved. Never replace them with guessed characters.
4. A model pattern is not an exact SKU. Exact order-code claims require the complete manufacturer-issued code and a source that ties that code to the relevant configuration.
5. Brake, encoder/feedback, shaft, oil seal, connector, cable direction/length and other options must not be inferred from rated power.
6. Network/control interface is recorded only when the source establishes it for the drive variant. A drive family may include variants with different interfaces.

## 4. Evidence and numeric fields

Each record captures source ID, document revision, PDF page, section/table, confidence, review status, applicability scope and notes. Numeric values are stored as CSV text for schema portability; units are encoded in field names. Empty values mean not published or not verified in the cited pairing source, not zero.

Manufacturer tables may report rated and maximum torque/speed separately. Do not interchange them. Values copied from a table are product documentation evidence, not independent measurements.

## 5. Initial evidence set (56.205)

The initial CSV contains four proposed records:

- Delta ASDA-A3 220 V, 200 W: ECM-A3L-C low-inertia, ECM-A3H-C high-inertia and ECM-B3M-C medium-inertia model patterns paired by the official table with the ASD-A3-0221 drive family. The table does not resolve the complete drive suffix or every motor option position; these remain conditional family-pattern pairings, not exact orderable SKUs.
- Siemens SINAMICS V90 PN 200 V: SIMOTICS S-1FL6 0.2 kW / 0.64 N·m / 3000 rpm model pattern listed with drive order number 6SL3210-5FB10-2UF0. The motor's mechanical option placeholder remains unresolved. The table identifies 1/3-phase 200–240 VAC supply and FSB drive frame; this does not select a specific brake/shaft/connector order configuration.

Source references are reused from SRC-01-1023 (Delta ASDA-A3 manual, §1.3, printed pages 1-11/1-12) and SRC-01-1024 (Siemens V90 PN Operating Instructions, §2.2, printed page 30). Source metadata is expanded in webpages/servo-motor-drive-compatibility-sources.md.

## 6. Validation rules

The repository validator checks unique pairing IDs, required evidence fields, registered source IDs, valid enum values, manufacturer-consistent drive/motor pairs, numeric formatting, source-to-family identity, and conservative candidate rules. A confirmed pairing must have official evidence. A proposed record remains non-operational pending domain review. The validator does not decide physical compatibility, commissioning safety, dynamic load suitability or order-code availability.

## 7. Known limitations

No real motors/drives were purchased, wired, parameterized or operated for this task. No encoder protocol, brake voltage/current, cable pinout, connector compatibility, firmware matrix, inertia ratio/load matching, thermal duty, regenerative energy, safety function or EtherCAT/PROFINET interoperability test was performed. Before procurement or commissioning, verify exact nameplates/order numbers, current manufacturer documentation, firmware, cable/accessory configuration, motor ID/encoder setup, brake wiring and application sizing.
