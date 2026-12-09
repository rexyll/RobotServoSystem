# Servo product, order-code, BOM and asset-object association model — 56.203

## 1. Purpose

This specification connects the generic reference object hierarchy RBS-SERVO-OBJECT to manufacturer product families, exact product models, orderable configurations, manufacturer BOM/parts-list items and installed asset instances. These are distinct identity layers and must not be collapsed into a single product string.

## 2. Identity layers and cardinality

1. **Generic object type** — object_model_id + object_model_version + object_code; for example RBS-SERVO-OBJECT / 1.0.0 / OBJ.SUBSYS.DRIVE. It classifies a kind of object, not a product or installed unit.
2. **Manufacturer product family** — manufacturer + family name (for example Delta ASDA-A3 or Siemens SINAMICS V90). Family-level evidence does not prove every model option or internal component.
3. **Exact product model** — the manufacturer's exact model designation, including suffixes and hardware/voltage variants where applicable.
4. **Orderable configuration** — exact order code/catalog number and its option/configuration scope. Do not normalize away suffixes or treat a family name as an order code.
5. **BOM / parts-list item** — manufacturer or controlled engineering BOM identity, revision, item identifier, part number and part revision. A product manual or family catalogue is not automatically a BOM.
6. **Installed asset instance** — project/CMDB asset ID, serial number, installation location and lifecycle. The CSV uses separate asset_id, serial_number and configuration_id fields; an asset-instantiates-product relation requires both asset_id and an exact order_code. FRACAS component_id remains an instance identifier; it is not a generic object code, order code or part number.

One product may realize multiple generic object types; one generic object type may occur in many product families/models. BOM items can be many-to-many with object types where a part is integrated, shared or physically spans boundaries. Preserve explicit relationship records rather than flattening these relationships.

## 3. Relationship types

- family_scope_reference: family-level contextual association only; not an exact implementation or BOM claim.
- model_implements_object: an exact model is documented as implementing the generic object type.
- order_code_configures_object: an exact orderable configuration is linked to the object type.
- bom_item_realizes_object: a specific BOM/parts-list item and revision realizes the object type.
- asset_instantiates_orderable_product: an installed asset instance is linked to an exact order code and serial/configuration evidence.

Do not use family_scope_reference as a substitute for exact model, order code or BOM evidence.

## 4. Evidence and lifecycle

Each row records the object model/version/code, manufacturer, product family, optional exact model/order code/BOM item, relationship type, evidence type, source ID, document revision/date, applicability scope, confidence, review status and optional validity interval.

Evidence types distinguish official product catalogues, manuals, BOMs, parts lists, ordering guides, supplier declarations, engineering inference and user-supplied records. Evidence must be specific enough for the relationship asserted. A family catalogue can support a family-level association; it cannot establish an internal part number unless it actually publishes that part number and its applicability.

Status meanings:
- proposed: captured but not approved for operational/procurement use.
- reviewed: reviewed by a designated reviewer; not necessarily accepted for interchangeability or procurement.
- accepted: evidence and scope have been checked for the precise relationship type.
- rejected / superseded: retained for audit history.

Confidence is not a substitute for source quality. accepted relationships require high or medium confidence; family-only contextual rows remain proposed until reviewed.

## 5. BOM and part-number rules

- BOM identity, revision, item ID, part number and part revision are separate fields.
- A BOM item relationship requires BOM ID, BOM revision, BOM item ID and part number.
- Do not infer replaceability, interchangeability, repair procedure, safety applicability, stock availability or supplier equivalence from a generic object mapping.
- A part number may be a purchased assembly, subassembly, service spare, consumable or document-only reference; record the manufacturer's classification and service context when available.
- Engineering BOM, manufacturing BOM, service BOM and as-maintained/as-built records are distinct views. Record the BOM type in the source/record context before comparing them.
- Effectivity, serial-number ranges, regional voltage variants, firmware/hardware compatibility and option codes must be retained where the source defines them.

## 6. Initial evidence-backed sample (56.203)

The initial CSV contains two proposed family-scope references:
- Delta Electronics ASDA-A3 → generic servo-drive subsystem, based on the existing Delta official ASDA-A3 catalogue record SRC-01-0636.
- Siemens SINAMICS V90 → generic servo-drive subsystem, based on the existing official V90 Getting Started Guide record SRC-01-1014.

These rows deliberately leave exact product model, order code, BOM ID/revision, BOM item, part number and part revision empty. The cited documents support product-family context only for this dataset; no internal parts list or exact spare-part relationship has been established. This is not a validated product catalogue.

## 7. Validation contract

The repository validator checks exact CSV header and unique link IDs; object model/version/code references resolve to the generic object hierarchy; source IDs exist in the source register; allowed relationship/evidence/confidence/status vocabularies; family-only rows cannot contain exact model/order-code/BOM/part claims; BOM item rows carry the minimum BOM identity fields; accepted rows meet the minimum confidence rule.

These are structural and traceability checks. They do not verify source document contents, manufacturer's current product lifecycle, orderability, physical configuration, BOM correctness, supplier authenticity or field installation.

## 8. Non-goals and safety boundary

No BOM is fabricated. No user procurement record is silently promoted to official manufacturer data. No asset serial number, installed component identity, replacement compatibility or root cause is inferred. Before procurement, maintenance, safety assessment or change control, verify the exact manufacturer document revision, order code, hardware/firmware, region, serial/effectivity and current official parts list with the responsible supplier/manufacturer.

## 9. Exact order-code linkage extension (56.204)

The relationship register now includes the exact Siemens SINAMICS V90 PN 200 V order number `6SL3210-5FB10-2UF0`, supported by source SRC-01-1024. The relation to generic `OBJ.SUBSYS.DRIVE` remains `proposed / medium` pending project review. It is not a BOM item, service spare, installed asset instance or procurement approval. Parameter observations for this order number are held separately in `servo-product-parameter-evidence-v1.csv`; they must not be copied into the relationship row or generalized to other variants.
