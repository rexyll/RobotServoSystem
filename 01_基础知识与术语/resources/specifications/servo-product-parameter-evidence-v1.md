# Servo exact model, order-code and parameter evidence model — 56.204

## 1. Purpose

Record product parameters as source-backed observations attached to an explicit identity level. A parameter value must never silently inherit from a family, code pattern or neighboring order number.

## 2. Identity levels

- `family_reference`: contextual family information only; no exact model/order claim.
- `model_code_candidate`: a model string composed/interpreted from a manufacturer's code convention, but exact combination/orderability is not confirmed.
- `exact_order_code`: exact manufacturer catalog/order number appears in an official document table or nameplate context.

Only `exact_order_code` records may be treated as order-number-specific parameter rows. Candidate model-code rows remain `proposed` and low confidence until the manufacturer/distributor confirms the complete combination.

## 3. Parameter record fields

The CSV stores parameter ID, manufacturer, family, model, order code, identity level, parameter code/label, numeric or text value, unit, condition, source ID, document title/revision, PDF page, section/table, evidence type, confidence, review status, applicability scope and notes.

- Numeric and text values are distinct. Each record must contain exactly one of `value_numeric` or `value_text`.
- Units are explicit; no implicit unit conversion is performed.
- The condition and applicability scope travel with every value. Voltage variant, phase, frame size, operating condition and product revision are not optional context.
- PDF page and printed section/table are both retained where available.
- A parameter code identifies the engineering meaning, not the manufacturer's parameter number unless explicitly stated.

## 4. Evidence-backed initial records (56.204)

### Delta ASDA-A3 model-code candidate

The 2023-03-23 Delta official manual explains the drive model code:
- power code `02` denotes 200 W;
- input code `21` denotes 220 V, single-/three-phase;
- model type `E` lists EtherCAT, STO and E-CAM features in the 220 V feature table.

The same section warns that its code examples are naming-convention demonstrations and some combinations are unavailable for purchase; distributors must confirm availability. Therefore `ASD-A3-0221-E` is stored only as a `model_code_candidate`, with no order code, low confidence and proposed status. These rows represent code interpretation, not confirmed measured/product ratings or a purchasable SKU. Full-closed-loop feature is marked with an asterisk and described as coming soon; it is deliberately not normalized to an available feature.

### Siemens SINAMICS V90 PN 200 V

The Siemens official Operating Instructions A5E37208830 (04/2016), section 2.1.1 and 2.6, explicitly list order number `6SL3210-5FB10-2UF0`. The 200 V variant table associates that order-number column with rated output current 1.4 A, maximum output current 4.2 A, maximum supported motor power 0.2 kW, 200–240 VAC supply, input current 3.0 A single-phase / 1.8 A three-phase, 0.7 kVA supply capacity, self-cooled FSB frame, 50 × 170 × 170 mm outline and 1.25 kg weight. Output frequency range is 0–330 Hz. The CSV records each parameter separately and retains the manual revision and page.

These are manufacturer-published values for the specified order number and variant, not a guarantee that the installed unit matches. Confirm the nameplate, regional configuration, hardware/firmware revision and current manufacturer documentation before design or procurement decisions.

## 5. Validation contract

The validator checks:
- exact CSV header, unique parameter IDs and source registration;
- exactly one numeric or text value per record;
- identity-level rules (candidate models cannot carry order codes and must remain proposed/low);
- exact-order-code rows must include an order code;
- document revision, page, section/table, condition and applicability are present;
- allowed evidence, confidence and status vocabularies.

Validation is structural. It does not re-open source PDFs, prove current availability, validate a live nameplate, confirm compatibility, certify performance or approve procurement.

## 6. Non-goals

No inferred order code, BOM, motor-drive pairing or field asset identity is created. No value is copied between similar models or voltage variants. No parameter is treated as a safety limit unless its source and applicable safety context explicitly establish that role.
