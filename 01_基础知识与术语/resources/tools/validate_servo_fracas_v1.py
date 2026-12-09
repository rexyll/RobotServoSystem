#!/usr/bin/env python3
"""Structural validator for Robot Servo FRACAS, taxonomy and FMEA cross-references; stdlib only."""
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schemas/servo-fracas-event-v1.schema.json"
FIXTURE = ROOT / "examples/servo-fracas-synthetic-example-v1.json"
SOURCES = ROOT / "sources.md"
TAXONOMY = ROOT / "templates/servo-failure-taxonomy-v1.csv"
VENDOR_MAP = ROOT / "templates/servo-vendor-alarm-mapping-v1.csv"
FMEA_LINK = ROOT / "templates/servo-fmea-taxonomy-link-v1.csv"

TABLES = {
 "servo-fracas-event-register-v1.csv": ["event_id","revision","status","disposition","asset_id","robot_id","axis_id","component_id","component_object_model_id","component_object_model_version","component_object_code","serial_number","manufacturer","model","hardware_revision","firmware_version","configuration_id","occurred_at","occurrence_status","detected_at","reported_at","acknowledged_at","impact_start_at","shutdown_at","verified_at","available_at","production_released_at","closed_at","reported_by_role","symptom_summary","source_system","work_order_id","data_origin","evidence_grade","root_cause_status","closure_summary","created_at","updated_at"],
 "servo-fracas-failure-item-v1.csv": ["failure_item_id","event_id","revision","item_role","component_id","component_object_model_id","component_object_model_version","component_object_code","part_number","serial_number","manufacturer","model","hardware_revision","firmware_version","failure_mode_code","failure_mode_label","failure_cause_code","failure_cause_label","failure_mechanism_code","failure_mechanism_label","local_effect","system_effect","severity","detectability","classification_scheme","classification_edition","mapping_status","disposition","notes","symptom_scheme_id","symptom_scheme_version","symptom_code","failure_mode_scheme_id","failure_mode_scheme_version","failure_cause_scheme_id","failure_cause_scheme_version","failure_mechanism_scheme_id","failure_mechanism_scheme_version"],
 "servo-fracas-exposure-measurement-v1.csv": ["exposure_id","event_id","asset_id","window_start","window_end","exposure_type","value","unit","counter_name","counter_value","counter_reset_status","measurement_method","uncertainty_value","uncertainty_unit","evidence_id","source_system","notes"],
 "servo-fracas-maintenance-activity-v1.csv": ["activity_id","event_id","activity_type","start_at","end_at","equipment_state","counts_toward_equipment_downtime","concurrency_group_id","labor_seconds","work_order_id","performed_by_role","activity_result","notes"],
 "servo-fracas-corrective-action-v1.csv": ["action_id","event_id","action_type","title","description","owner_role","opened_at","due_at","implemented_at","verification_start_at","verification_end_at","verification_method","effectiveness_status","configuration_scope","recurrence_check_window","status","evidence_id","notes"],
 "servo-fracas-evidence-register-v1.csv": ["evidence_id","event_id","related_record_type","related_record_id","evidence_type","uri","sha256","media_type","acquired_at","acquired_by_role","source_system","acquisition_method","originality","chain_of_custody_ref","confidentiality","retention_until","notes"],
}
TAXONOMY_COLUMNS = ["scheme_id","scheme_version","classification_dimension","code","parent_code","level","preferred_label","definition","applicable_object","inclusion_notes","exclusion_notes","status","source_ids","created_on","reviewed_on"]
VENDOR_COLUMNS = ["mapping_id","manufacturer","product_family","model_scope","hardware_revision_scope","firmware_scope","native_code","native_code_type","vendor_label","vendor_severity","stop_method","reset_policy","document_id","document_revision","document_url","page_or_section","project_scheme_id","project_scheme_version","project_code","mapping_relation","rationale","confidence","review_status","source_id","notes"]
FMEA_COLUMNS = ["link_id","analysis_id","analysis_revision","analysis_item_id","asset_level","taxonomy_scheme_id","taxonomy_scheme_version","classification_dimension","taxonomy_code","classification_role","relationship_status","evidence_grade","applicability_scope","source_reference","reviewed_by_role","reviewed_at","notes"]
DIMENSIONS = {"symptom", "failure_mode", "mechanism", "cause", "effect"}
FMEA_ROLES = {"primary", "contributing", "local_effect", "system_effect", "task_effect", "candidate"}
FMEA_STATUSES = {"proposed", "reviewed", "accepted", "rejected", "superseded"}
MAPPING_RELATIONS = {"exact_semantic_match", "broader_than", "narrower_than", "candidate_match", "not_mappable", "superseded_by"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_rows(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames or [], list(reader)


def source_ids():
    text = SOURCES.read_text(encoding="utf-8")
    return set(re.findall(r"SRC-01-\d{4}", text))


def validate_taxonomy(registered_sources):
    header, rows = read_rows(TAXONOMY)
    require(header == TAXONOMY_COLUMNS, "taxonomy CSV header mismatch")
    index = {}
    for row in rows:
        key = (row["scheme_id"], row["scheme_version"], row["code"])
        require(all(key), f"taxonomy row has incomplete identity: {key}")
        require(key not in index, f"duplicate taxonomy identity: {key}")
        require(row["classification_dimension"] in DIMENSIONS, f"invalid taxonomy dimension: {key}")
        require(row["status"] in {"proposed", "active", "deprecated", "retired"}, f"invalid taxonomy status: {key}")
        for source_id in filter(None, (x.strip() for x in row["source_ids"].split(";"))):
            require(source_id in registered_sources, f"unregistered taxonomy source {source_id}: {key}")
        index[key] = row
    for key, row in index.items():
        parent = row["parent_code"].strip()
        if parent:
            parent_key = (row["scheme_id"], row["scheme_version"], parent)
            require(parent_key in index, f"dangling taxonomy parent {parent_key}")
            require(index[parent_key]["classification_dimension"] == row["classification_dimension"],
                    f"taxonomy parent dimension mismatch: {key}")
    return index


def validate_vendor_mapping(taxonomy, registered_sources):
    header, rows = read_rows(VENDOR_MAP)
    require(header == VENDOR_COLUMNS, "vendor mapping CSV header mismatch")
    ids, exact_scopes = set(), set()
    for row in rows:
        mid = row["mapping_id"].strip()
        require(mid and mid not in ids, f"empty/duplicate vendor mapping ID: {mid}")
        ids.add(mid)
        require(row["mapping_relation"] in MAPPING_RELATIONS, f"invalid mapping relation: {mid}")
        require(row["source_id"] in registered_sources, f"unregistered mapping source: {mid}")
        key = (row["project_scheme_id"], row["project_scheme_version"], row["project_code"])
        require(key in taxonomy, f"vendor mapping has dangling taxonomy target: {mid} -> {key}")
        scope = tuple(row[k] for k in ("manufacturer","product_family","model_scope","hardware_revision_scope",
                                       "firmware_scope","native_code","document_id","document_revision"))
        require(all(scope), f"vendor mapping lacks exact code/applicability scope: {mid}")
        require(scope not in exact_scopes, f"duplicate vendor code in identical product/document scope: {mid}")
        exact_scopes.add(scope)


def validate_fmea_links(taxonomy):
    header, rows = read_rows(FMEA_LINK)
    require(header == FMEA_COLUMNS, "FMEA taxonomy link CSV header mismatch")
    ids, relations = set(), set()
    for row in rows:
        link_id = row["link_id"].strip()
        require(link_id and link_id not in ids, f"empty/duplicate FMEA link ID: {link_id}")
        ids.add(link_id)
        required = ("analysis_id","analysis_revision","analysis_item_id","taxonomy_scheme_id",
                    "taxonomy_scheme_version","classification_dimension","taxonomy_code")
        require(all(row[k].strip() for k in required), f"incomplete FMEA/taxonomy identity: {link_id}")
        key = (row["taxonomy_scheme_id"], row["taxonomy_scheme_version"], row["taxonomy_code"])
        require(key in taxonomy, f"dangling FMEA taxonomy target: {link_id} -> {key}")
        require(row["classification_dimension"] == taxonomy[key]["classification_dimension"],
                f"FMEA link dimension mismatch: {link_id}")
        require(row["classification_role"] in FMEA_ROLES, f"invalid FMEA classification role: {link_id}")
        require(row["relationship_status"] in FMEA_STATUSES, f"invalid FMEA relationship status: {link_id}")
        require(row["evidence_grade"] in {"E0","E1","E2","E3","SYNTHETIC"}, f"invalid FMEA evidence grade: {link_id}")
        if row["relationship_status"] in {"reviewed","accepted"}:
            require(row["source_reference"].strip(), f"reviewed/accepted FMEA link lacks source reference: {link_id}")
            require(taxonomy[key]["status"] == "active", f"reviewed/accepted FMEA link targets non-active taxonomy node: {link_id}")
        relation = (row["analysis_id"],row["analysis_revision"],row["analysis_item_id"],*key,row["classification_role"])
        require(relation not in relations, f"duplicate FMEA taxonomy relation: {link_id}")
        relations.add(relation)


def validate_failure_item_taxonomy(taxonomy, object_hierarchy):
    _, rows = read_rows(ROOT / "templates/servo-fracas-failure-item-v1.csv")
    groups = [
        ("symptom_scheme_id","symptom_scheme_version","symptom_code","symptom"),
        ("failure_mode_scheme_id","failure_mode_scheme_version","failure_mode_code","failure_mode"),
        ("failure_cause_scheme_id","failure_cause_scheme_version","failure_cause_code","cause"),
        ("failure_mechanism_scheme_id","failure_mechanism_scheme_version","failure_mechanism_code","mechanism"),
    ]
    for row in rows:
        validate_component_object_reference(row, object_hierarchy, "Failure Item")
        for scheme_field, version_field, code_field, dimension in groups:
            values = [row[scheme_field].strip(), row[version_field].strip(), row[code_field].strip()]
            require(not any(values) or all(values), f"incomplete FRACAS taxonomy reference in {code_field}")
            if all(values):
                key = tuple(values)
                require(key in taxonomy, f"FRACAS Failure Item has dangling taxonomy reference: {key}")
                require(taxonomy[key]["classification_dimension"] == dimension,
                        f"FRACAS taxonomy dimension mismatch: {key}")



PRODUCT_OBJECT_LINK = ROOT / "templates/servo-product-object-bom-link-v1.csv"
PRODUCT_OBJECT_SCHEMA = ROOT / "schemas/servo-product-object-bom-link-v1.schema.json"
PRODUCT_PARAMETER_CSV = ROOT / "templates/servo-product-parameter-evidence-v1.csv"
PRODUCT_PARAMETER_SCHEMA = ROOT / "schemas/servo-product-parameter-evidence-v1.schema.json"
MOTOR_DRIVE_COMPATIBILITY = ROOT / "templates/servo-motor-drive-compatibility-v1.csv"
MOTOR_DRIVE_COMPATIBILITY_SCHEMA = ROOT / "schemas/servo-motor-drive-compatibility-v1.schema.json"
MOTOR_DRIVE_COMPATIBILITY_COLUMNS = ["pairing_id","manufacturer","drive_family","drive_model_pattern","drive_order_code","motor_family","motor_model_pattern","motor_order_code","drive_voltage_variant","motor_rated_power_kw","motor_rated_torque_nm","motor_max_torque_nm","motor_rated_speed_rpm","motor_max_speed_rpm","motor_shaft_height_mm","motor_rated_current_a","feedback_type","brake_option","connector_shaft_configuration","control_network_type","compatibility_type","evidence_type","source_id","document_revision","pdf_page","section_or_table","confidence","review_status","applicability_scope","notes"]
MOTOR_DRIVE_COMPATIBILITY_TYPES = {"manufacturer_confirmed_pairing","conditional_pairing","optional_configuration","inferred_candidate"}

FEEDBACK_BRAKE_INTERFACE = ROOT / "templates/servo-feedback-brake-cable-interface-v1.csv"
FEEDBACK_BRAKE_INTERFACE_SCHEMA = ROOT / "schemas/servo-feedback-brake-cable-interface-v1.schema.json"
FEEDBACK_BRAKE_INTERFACE_COLUMNS = ["interface_record_id","manufacturer","drive_family","drive_model_scope","motor_family","motor_model_scope","interface_category","drive_interface","motor_interface","signal_or_function","cable_type","cable_order_pattern","connector_drive_side","connector_motor_side","supply_or_electrical_requirements","configuration_parameters","firmware_dependency","compatibility_relation","source_id","document_revision","pdf_page","section_or_table","confidence","review_status","applicability_scope","notes"]
FEEDBACK_INTERFACE_CATEGORIES = {"incremental_encoder","absolute_encoder","encoder_type_and_motor_id","motor_power_cable","holding_brake","firmware_motor_id_support"}
FEEDBACK_COMPATIBILITY_RELATIONS = {"manufacturer_documented_interface","conditional_option","configuration_dependent","firmware_dependent"}
PRODUCT_PARAMETER_COLUMNS = ["parameter_record_id","manufacturer","product_family","product_model","order_code","identity_level","parameter_code","parameter_label","value_numeric","value_text","unit","condition","source_id","document_title","document_revision","pdf_page","section_or_table","evidence_type","confidence","review_status","applicability_scope","notes"]
PRODUCT_PARAMETER_IDENTITIES = {"family_reference","model_code_candidate","exact_order_code"}
PRODUCT_PARAMETER_EVIDENCE = {"official_product_manual","official_product_catalogue","official_datasheet","official_ordering_guide","supplier_declaration","engineering_inference","user_supplied_record"}
PRODUCT_LINK_COLUMNS = ["link_id","object_model_id","object_model_version","object_code","manufacturer","product_family","product_model","order_code","bom_id","bom_revision","bom_item_id","part_number","part_revision","asset_id","serial_number","configuration_id","relationship_type","evidence_type","source_id","document_revision","document_date","applicability_scope","confidence","review_status","valid_from","valid_to","applicability_note"]
PRODUCT_RELATIONS = {"family_scope_reference","model_implements_object","order_code_configures_object","bom_item_realizes_object","asset_instantiates_orderable_product"}
PRODUCT_EVIDENCE = {"official_product_catalogue","official_product_manual","official_bom","official_parts_list","official_ordering_guide","supplier_declaration","engineering_inference","user_supplied_record"}

OBJECT_HIERARCHY = ROOT / "templates/servo-asset-object-hierarchy-v1.csv"
CROSS_VENDOR = ROOT / "templates/servo-cross-vendor-semantic-relations-v1.csv"
OBJECT_COLUMNS = ["model_id","model_version","object_code","parent_code","object_level","object_type","preferred_label","definition","applicable_object","source_ids","status","notes"]
CROSS_VENDOR_COLUMNS = ["relation_id","source_mapping_id","target_mapping_id","normalized_scheme_id","normalized_scheme_version","normalized_code","relation_type","confidence","review_status","rationale","source_ids","applicability_notes"]
OBJECT_TYPES = {"system","subsystem","component","subcomponent"}
CROSS_RELATIONS = {"exact_semantic_match","broader_than","narrower_than","candidate_match","not_equivalent","superseded_by"}


def validate_object_hierarchy(registered_sources):
    header, rows = read_rows(OBJECT_HIERARCHY)
    require(header == OBJECT_COLUMNS, "object hierarchy CSV header mismatch")
    index = {}
    for row in rows:
        key = (row["model_id"], row["model_version"], row["object_code"])
        require(all(key) and key not in index, f"empty/duplicate object identity: {key}")
        require(row["object_type"] in OBJECT_TYPES, f"invalid object type: {key}")
        require(row["status"] in {"proposed","active","deprecated","retired"}, f"invalid object status: {key}")
        try:
            level = int(row["object_level"])
        except ValueError:
            require(False, f"invalid object level: {key}")
        require(level >= 0, f"negative object level: {key}")
        require(row["preferred_label"].strip() and row["definition"].strip(), f"object label/definition missing: {key}")
        for source_id in filter(None, (x.strip() for x in row["source_ids"].split(";"))):
            require(source_id in registered_sources, f"unregistered object source {source_id}: {key}")
        index[key] = row
    for key, row in index.items():
        parent = row["parent_code"].strip()
        level = int(row["object_level"])
        if not parent:
            require(level == 0, f"non-root object lacks parent: {key}")
            continue
        parent_key = (row["model_id"], row["model_version"], parent)
        require(parent_key in index, f"dangling object parent: {key} -> {parent_key}")
        require(int(index[parent_key]["object_level"]) == level - 1, f"object parent level mismatch: {key}")
    for key in index:
        seen = set()
        cursor = key
        while cursor in index and index[cursor]["parent_code"].strip():
            require(cursor not in seen, f"object hierarchy cycle: {key}")
            seen.add(cursor)
            row = index[cursor]
            cursor = (row["model_id"], row["model_version"], row["parent_code"].strip())
    return index


def validate_cross_vendor_relations(taxonomy, registered_sources):
    header, rows = read_rows(CROSS_VENDOR)
    require(header == CROSS_VENDOR_COLUMNS, "cross-vendor relation CSV header mismatch")
    _, mapping_rows = read_rows(VENDOR_MAP)
    mappings = {row["mapping_id"]: row for row in mapping_rows}
    ids = set()
    for row in rows:
        rid = row["relation_id"].strip()
        require(rid and rid not in ids, f"empty/duplicate cross-vendor relation ID: {rid}")
        ids.add(rid)
        source = row["source_mapping_id"].strip()
        target = row["target_mapping_id"].strip()
        require(source in mappings and target in mappings and source != target, f"invalid cross-vendor mapping endpoints: {rid}")
        require(row["relation_type"] in CROSS_RELATIONS, f"invalid cross-vendor relation type: {rid}")
        require(row["confidence"] in {"high","medium","low","unassessed"}, f"invalid cross-vendor confidence: {rid}")
        require(row["review_status"] in FMEA_STATUSES, f"invalid cross-vendor review status: {rid}")
        key = (row["normalized_scheme_id"],row["normalized_scheme_version"],row["normalized_code"])
        require(key in taxonomy, f"cross-vendor relation has dangling taxonomy target: {rid} -> {key}")
        require(taxonomy[key]["classification_dimension"] == "symptom", f"cross-vendor normalized target must be symptom: {rid}")
        for source_id in filter(None, (x.strip() for x in row["source_ids"].split(";"))):
            require(source_id in registered_sources, f"unregistered cross-vendor source {source_id}: {rid}")
        if row["review_status"] in {"reviewed","accepted"}:
            require(row["rationale"].strip() and row["applicability_notes"].strip(), f"reviewed cross-vendor relation lacks rationale/scope: {rid}")
        if row["review_status"] == "accepted":
            require(row["relation_type"] == "exact_semantic_match", f"accepted relation must be exact semantic match: {rid}")
            require(mappings[source]["mapping_relation"] == "exact_semantic_match" and mappings[target]["mapping_relation"] == "exact_semantic_match",
                    f"accepted relation cannot depend on candidate native mappings: {rid}")



def validate_product_object_bom_links(object_hierarchy, registered_sources):
    header, rows = read_rows(PRODUCT_OBJECT_LINK)
    require(header == PRODUCT_LINK_COLUMNS, "product/object/BOM link CSV header mismatch")
    ids = set()
    for row in rows:
        link_id = row["link_id"].strip()
        require(link_id and link_id not in ids, f"empty/duplicate product-object link ID: {link_id}")
        ids.add(link_id)
        key = (row["object_model_id"], row["object_model_version"], row["object_code"])
        require(key in object_hierarchy, f"product-object link has dangling object target: {link_id} -> {key}")
        require(row["manufacturer"].strip() and row["product_family"].strip(), f"missing manufacturer/family: {link_id}")
        require(row["relationship_type"] in PRODUCT_RELATIONS, f"invalid product-object relationship: {link_id}")
        require(row["evidence_type"] in PRODUCT_EVIDENCE, f"invalid product-object evidence type: {link_id}")
        require(row["confidence"] in {"high","medium","low","unassessed"}, f"invalid product-object confidence: {link_id}")
        require(row["review_status"] in FMEA_STATUSES, f"invalid product-object review status: {link_id}")
        require(row["source_id"] in registered_sources, f"unregistered product-object source: {link_id}")
        require(row["applicability_scope"].strip(), f"missing product applicability scope: {link_id}")
        relation = row["relationship_type"]
        if relation == "family_scope_reference":
            require(not any(row[k].strip() for k in ("product_model","order_code","bom_id","bom_revision","bom_item_id","part_number","part_revision","asset_id","serial_number","configuration_id")),
                    f"family-scope row must not assert model/order/BOM/asset identity: {link_id}")
            require(row["review_status"] == "proposed", f"family-scope reference must remain proposed: {link_id}")
        if relation == "model_implements_object":
            require(row["product_model"].strip(), f"model relationship lacks exact product model: {link_id}")
        if relation == "order_code_configures_object":
            require(row["product_model"].strip() and row["order_code"].strip(), f"order-code relationship lacks exact model/order code: {link_id}")
        if relation == "bom_item_realizes_object":
            require(all(row[k].strip() for k in ("bom_id","bom_revision","bom_item_id","part_number")),
                    f"BOM item relationship lacks BOM identity/part number: {link_id}")
        if relation == "asset_instantiates_orderable_product":
            require(row["order_code"].strip() and row["asset_id"].strip(),
                    f"asset relationship requires exact order code and asset_id: {link_id}")
        if row["review_status"] == "accepted":
            require(row["confidence"] in {"high","medium"}, f"accepted product-object link has insufficient confidence: {link_id}")
            require(row["evidence_type"] not in {"engineering_inference"}, f"accepted product-object link cannot rely solely on inference: {link_id}")
    return len(rows)



def validate_product_parameter_evidence(registered_sources):
    header, rows = read_rows(PRODUCT_PARAMETER_CSV)
    require(header == PRODUCT_PARAMETER_COLUMNS, "product parameter evidence CSV header mismatch")
    ids = set()
    for row in rows:
        rid = row["parameter_record_id"].strip()
        require(rid and rid not in ids, f"empty/duplicate product parameter record ID: {rid}")
        ids.add(rid)
        require(all(row[k].strip() for k in ("manufacturer","product_family","product_model","parameter_code",
                "parameter_label","condition","source_id","document_title","document_revision","pdf_page",
                "section_or_table","applicability_scope","notes")), f"incomplete product parameter evidence row: {rid}")
        require(row["identity_level"] in PRODUCT_PARAMETER_IDENTITIES, f"invalid product identity level: {rid}")
        require(row["evidence_type"] in PRODUCT_PARAMETER_EVIDENCE, f"invalid product parameter evidence type: {rid}")
        require(row["confidence"] in {"high","medium","low","unassessed"}, f"invalid product parameter confidence: {rid}")
        require(row["review_status"] in FMEA_STATUSES, f"invalid product parameter review status: {rid}")
        require(row["source_id"] in registered_sources, f"unregistered product parameter source: {rid}")
        numeric, textual = row["value_numeric"].strip(), row["value_text"].strip()
        require(bool(numeric) != bool(textual), f"product parameter must contain exactly one numeric or text value: {rid}")
        if numeric:
            try:
                float(numeric)
            except ValueError as exc:
                raise ValueError(f"non-numeric parameter value: {rid}") from exc
        if row["identity_level"] == "model_code_candidate":
            require(not row["order_code"].strip(), f"candidate model-code row must not claim an order code: {rid}")
            require(row["review_status"] == "proposed" and row["confidence"] in {"low","unassessed"},
                    f"candidate model-code row must remain proposed/low confidence: {rid}")
        if row["identity_level"] == "exact_order_code":
            require(row["order_code"].strip(), f"exact-order-code parameter row lacks order code: {rid}")
        if row["review_status"] == "accepted":
            require(row["identity_level"] == "exact_order_code" and row["confidence"] in {"high","medium"},
                    f"accepted parameter evidence must be exact-order-code with sufficient confidence: {rid}")
    return len(rows)



def validate_motor_drive_compatibility(registered_sources):
    header, rows = read_rows(MOTOR_DRIVE_COMPATIBILITY)
    require(header == MOTOR_DRIVE_COMPATIBILITY_COLUMNS, "motor-drive compatibility CSV header mismatch")
    ids = set()
    for row in rows:
        rid = row["pairing_id"].strip()
        require(rid and rid not in ids, f"empty/duplicate motor-drive pairing ID: {rid}")
        ids.add(rid)
        required = ("manufacturer","drive_family","drive_model_pattern","motor_family","motor_model_pattern",
                    "drive_voltage_variant","source_id","document_revision","pdf_page","section_or_table",
                    "applicability_scope","notes")
        require(all(row[k].strip() for k in required), f"incomplete motor-drive pairing evidence: {rid}")
        require(row["compatibility_type"] in MOTOR_DRIVE_COMPATIBILITY_TYPES, f"invalid compatibility type: {rid}")
        require(row["evidence_type"] in PRODUCT_PARAMETER_EVIDENCE, f"invalid motor-drive evidence type: {rid}")
        require(row["confidence"] in {"high","medium","low","unassessed"}, f"invalid motor-drive confidence: {rid}")
        require(row["review_status"] in FMEA_STATUSES, f"invalid motor-drive review status: {rid}")
        require(row["source_id"] in registered_sources, f"unregistered motor-drive source: {rid}")
        require(row["manufacturer"].strip().lower() in {"delta electronics","siemens"}, f"unexpected manufacturer in initial pairing set: {rid}")
        require(row["drive_family"].strip() and row["motor_family"].strip(), f"missing product families: {rid}")
        for field in ("motor_rated_power_kw","motor_rated_torque_nm","motor_max_torque_nm",
                      "motor_rated_speed_rpm","motor_max_speed_rpm","motor_shaft_height_mm","motor_rated_current_a"):
            value = row[field].strip()
            if value:
                try:
                    number = float(value)
                except ValueError as exc:
                    raise ValueError(f"non-numeric {field} in motor-drive pairing {rid}") from exc
                require(number > 0, f"non-positive {field} in motor-drive pairing {rid}")
        if row["drive_order_code"].strip():
            require(not any(mark in row["drive_order_code"] for mark in ("□","❑","[","]","*")),
                    f"drive order code contains unresolved placeholder: {rid}")
        if row["motor_order_code"].strip():
            require(not any(mark in row["motor_order_code"] for mark in ("□","❑","[","]","*")),
                    f"motor order code contains unresolved placeholder: {rid}")
        if row["compatibility_type"] == "inferred_candidate":
            require(row["review_status"] == "proposed" and row["confidence"] in {"low","unassessed"}
                    and row["evidence_type"] == "engineering_inference",
                    f"inferred candidate must remain proposed/low and inference-only: {rid}")
        if row["compatibility_type"] == "manufacturer_confirmed_pairing":
            require(row["evidence_type"] in {"official_product_manual","official_product_catalogue","official_datasheet","official_ordering_guide"},
                    f"manufacturer-confirmed pairing requires official manufacturer evidence: {rid}")
        if row["review_status"] == "accepted":
            require(row["compatibility_type"] != "inferred_candidate" and row["confidence"] in {"high","medium"},
                    f"accepted motor-drive pairing cannot be inference-only/low confidence: {rid}")
        if row["manufacturer"] == "Delta Electronics":
            require(row["drive_family"] == "ASDA-A3" and row["motor_family"] in {"ECM-A3L-C","ECM-A3H-C","ECM-B3M-C"},
                    f"Delta pairing family mismatch: {rid}")
            require(row["source_id"] == "SRC-01-1023", f"Delta pairing must cite the registered A3 manual: {rid}")
            require(row["compatibility_type"] == "conditional_pairing" and not row["drive_order_code"].strip()
                    and not row["motor_order_code"].strip(),
                    f"Delta unresolved option patterns must not be promoted to exact order codes: {rid}")
        if row["manufacturer"] == "Siemens":
            require(row["drive_family"] == "SINAMICS V90 PN 200 V" and row["motor_family"] == "SIMOTICS S-1FL6",
                    f"Siemens pairing family mismatch: {rid}")
            require(row["source_id"] == "SRC-01-1024", f"Siemens pairing must cite the registered V90 PN manual: {rid}")
            require(row["drive_order_code"] == "6SL3210-5FB10-2UF0",
                    f"Siemens pairing drive order code mismatch: {rid}")
            require("□" in row["motor_model_pattern"] and not row["motor_order_code"].strip(),
                    f"Siemens motor option placeholder must remain unresolved: {rid}")
    return len(rows)



def validate_feedback_brake_interfaces(registered_sources):
    header, rows = read_rows(FEEDBACK_BRAKE_INTERFACE)
    require(header == FEEDBACK_BRAKE_INTERFACE_COLUMNS, "feedback/brake/cable interface CSV header mismatch")
    ids = set()
    for row in rows:
        rid = row["interface_record_id"].strip()
        require(rid and rid not in ids, f"empty/duplicate feedback interface ID: {rid}")
        ids.add(rid)
        required = ("manufacturer","drive_family","drive_model_scope","motor_family","motor_model_scope",
                    "interface_category","drive_interface","motor_interface","signal_or_function",
                    "cable_type","connector_drive_side","connector_motor_side","supply_or_electrical_requirements",
                    "configuration_parameters","firmware_dependency","compatibility_relation","source_id",
                    "document_revision","pdf_page","section_or_table","applicability_scope","notes")
        require(all(row[k].strip() for k in required), f"incomplete feedback/brake/cable evidence: {rid}")
        require(row["interface_category"] in FEEDBACK_INTERFACE_CATEGORIES, f"invalid interface category: {rid}")
        require(row["compatibility_relation"] in FEEDBACK_COMPATIBILITY_RELATIONS, f"invalid interface relation: {rid}")
        require(row["source_id"] in registered_sources, f"unregistered feedback interface source: {rid}")
        require(row["confidence"] in {"high","medium","low","unassessed"}, f"invalid feedback interface confidence: {rid}")
        require(row["review_status"] in FMEA_STATUSES, f"invalid feedback interface review status: {rid}")
        require(row["review_status"] == "proposed", f"initial feedback interface records must remain proposed: {rid}")
        if row["manufacturer"] == "Delta Electronics":
            require(row["drive_family"] == "ASDA-A3" and row["source_id"] == "SRC-01-1025",
                    f"Delta feedback interface family/source mismatch: {rid}")
            require(row["motor_family"] in {"ECM-A3 / ECM-B3","ECM-A3 / ECM-B3"},
                    f"Delta motor family mismatch: {rid}")
        elif row["manufacturer"] == "Siemens":
            require(row["drive_family"] in {"SINAMICS V90 PN","SINAMICS V90 PN 200 V"} and row["motor_family"] == "SIMOTICS S-1FL6"
                    and row["source_id"] == "SRC-01-1026",
                    f"Siemens feedback interface family/source mismatch: {rid}")
        else:
            require(False, f"unexpected manufacturer in initial feedback interface set: {rid}")
        if row["interface_category"] == "firmware_motor_id_support":
            require(row["compatibility_relation"] == "firmware_dependent",
                    f"Motor ID support must be firmware-dependent: {rid}")
            require("not established" in row["firmware_dependency"].lower()
                    or "not provided" in row["firmware_dependency"].lower()
                    or "no version" in row["firmware_dependency"].lower(),
                    f"do not invent a firmware minimum version: {rid}")
        if row["compatibility_relation"] == "firmware_dependent":
            require(row["review_status"] == "proposed", f"firmware dependency must remain proposed: {rid}")
        if "...." in row["cable_order_pattern"]:
            require("not a complete" in row["notes"].lower() or "incomplete" in row["notes"].lower()
                    or "not complete" in row["notes"].lower(),
                    f"incomplete cable order pattern must be explicitly labelled: {rid}")
        if row["interface_category"] == "absolute_encoder":
            require("battery" in (row["signal_or_function"] + row["notes"]).lower(),
                    f"absolute encoder record must retain battery context: {rid}")
        if row["interface_category"] == "holding_brake":
            require("24" in row["supply_or_electrical_requirements"],
                    f"holding brake record must state voltage requirement where sourced: {rid}")
    return len(rows)


def validate_component_object_reference(record, object_hierarchy, record_label):
    fields = ("component_object_model_id","component_object_model_version","component_object_code")
    values = [record.get(field, "").strip() for field in fields]
    require(not any(values) or all(values), f"incomplete component object reference in {record_label}")
    if all(values):
        key = tuple(values)
        require(key in object_hierarchy, f"{record_label} has dangling component object reference: {key}")


def validate_event_component_objects(fixture, object_hierarchy):
    asset = fixture.get("asset", {})
    component_id = asset.get("component_id", "").strip()
    require(component_id, "fixture asset component_id must remain an instance identifier")
    ref = asset.get("component_object")
    if ref is not None:
        record = {
            "component_object_model_id": ref.get("model_id", ""),
            "component_object_model_version": ref.get("model_version", ""),
            "component_object_code": ref.get("object_code", "")
        }
        validate_component_object_reference(record, object_hierarchy, "FRACAS Event asset")
    require(ref is not None, "synthetic fixture must demonstrate an asset component_object reference")


def validate_failure_item_example(object_hierarchy):
    path = ROOT / "examples/servo-fracas-failure-item-synthetic-example-v1.csv"
    header, rows = read_rows(path)
    require(header == TABLES["servo-fracas-failure-item-v1.csv"], "synthetic Failure Item example header mismatch")
    require(len(rows) == 1, "synthetic Failure Item example must contain exactly one row")
    row = rows[0]
    require(row["failure_item_id"].startswith("SYN-") and row["event_id"].startswith("SYN-"),
            "Failure Item example identifiers must be synthetic")
    require(row["component_id"].startswith("SYN-"), "Failure Item component_id must be an instance identifier")
    validate_component_object_reference(row, object_hierarchy, "synthetic Failure Item example")
    require(row["component_object_code"] == "OBJ.DRIVE.INVERTER",
            "synthetic Failure Item example must point to the inverter object type")



LOAD_MATCHING_CSV = ROOT / "templates/servo-load-matching-case-v1.csv"
LOAD_MATCHING_SCHEMA = ROOT / "schemas/servo-load-matching-case-v1.schema.json"
LOAD_MATCHING_COLUMNS = ["case_id","scenario","mechanism_type","motor_model","load_inertia_motor_side_kg_m2","motor_rotor_inertia_kg_m2","gear_ratio_motor_to_load","transmission_efficiency","load_mass_kg","vertical_axis","screw_lead_m","acceleration_time_s","constant_speed_time_s","deceleration_time_s","dwell_time_s","cycle_time_s","max_speed_rpm","external_force_n","friction_force_n","continuous_torque_limit_nm","peak_torque_limit_nm","peak_torque_duration_limit_s","regenerative_absorption_j","source_id","evidence_type","confidence","review_status","assumptions"]

def validate_load_matching_cases(registered_sources):
    schema = json.loads(LOAD_MATCHING_SCHEMA.read_text(encoding="utf-8"))
    require(schema.get("$schema", "").endswith("2020-12/schema"), "unexpected load matching schema dialect")
    require(schema.get("type") == "object" and schema.get("additionalProperties") is False,
            "load matching schema must be a closed object")
    required = set(schema.get("required", []))
    require({"case_id","mechanism_type","load_inertia_motor_side_kg_m2","motor_rotor_inertia_kg_m2",
             "gear_ratio_motor_to_load","transmission_efficiency","cycle_time_s","review_status"} <= required,
            "load matching schema required fields incomplete")
    header, rows = read_rows(LOAD_MATCHING_CSV)
    require(header == LOAD_MATCHING_COLUMNS, "load matching CSV header mismatch")
    ids = set()
    numeric_fields = ["load_inertia_motor_side_kg_m2","motor_rotor_inertia_kg_m2","gear_ratio_motor_to_load",
                      "transmission_efficiency","load_mass_kg","acceleration_time_s","constant_speed_time_s",
                      "deceleration_time_s","dwell_time_s","cycle_time_s","max_speed_rpm","external_force_n",
                      "friction_force_n","continuous_torque_limit_nm","peak_torque_limit_nm",
                      "peak_torque_duration_limit_s","regenerative_absorption_j"]
    for row in rows:
        case_id = row["case_id"].strip()
        require(case_id and case_id not in ids, f"empty/duplicate load matching case ID: {case_id}")
        ids.add(case_id)
        require(row["mechanism_type"] in {"rotary_direct","gear_reducer","ball_screw","vertical_ball_screw","belt","rack_pinion","other"},
                f"invalid load matching mechanism type: {case_id}")
        values = {}
        for field in numeric_fields:
            try:
                values[field] = float(row[field])
            except (TypeError, ValueError):
                raise ValueError(f"invalid numeric field {field}: {case_id}")
            require(values[field] >= 0, f"negative load matching value {field}: {case_id}")
        require(values["motor_rotor_inertia_kg_m2"] > 0 and values["gear_ratio_motor_to_load"] > 0,
                f"motor inertia and ratio must be positive: {case_id}")
        require(0 < values["transmission_efficiency"] <= 1, f"invalid transmission efficiency: {case_id}")
        require(values["acceleration_time_s"] > 0 and values["deceleration_time_s"] > 0
                and values["cycle_time_s"] > 0, f"invalid motion timing: {case_id}")
        motion_time = sum(values[k] for k in ("acceleration_time_s","constant_speed_time_s","deceleration_time_s","dwell_time_s"))
        require(motion_time <= values["cycle_time_s"] + 1e-9, f"motion segments exceed cycle time: {case_id}")
        require(values["peak_torque_limit_nm"] >= values["continuous_torque_limit_nm"],
                f"peak torque limit below continuous limit: {case_id}")
        require(row["vertical_axis"].lower() in {"true","false"}, f"invalid vertical_axis boolean: {case_id}")
        if row["vertical_axis"].lower() == "true":
            require(row["mechanism_type"] == "vertical_ball_screw" and row["screw_lead_m"].strip(),
                    f"vertical axis requires vertical_ball_screw and screw lead: {case_id}")
            require(float(row["screw_lead_m"]) > 0, f"vertical axis screw lead must be positive: {case_id}")
        if row["source_id"].strip():
            require(row["source_id"].strip() in registered_sources, f"unregistered load matching source: {case_id}")
        require(row["evidence_type"] in {"manufacturer_documentation","engineering_calculation","synthetic_calculation","measured"},
                f"invalid load matching evidence type: {case_id}")
        require(row["confidence"] in {"low","medium","high"}, f"invalid load matching confidence: {case_id}")
        require(row["review_status"] in {"proposed","reviewed","accepted","rejected"}, f"invalid load matching status: {case_id}")
        if row["evidence_type"] == "synthetic_calculation":
            require(case_id.startswith("SYN-") and row["confidence"] == "low" and row["review_status"] == "proposed",
                    f"synthetic load matching cases must remain SYN/low/proposed: {case_id}")
        require(row["assumptions"].strip(), f"load matching assumptions missing: {case_id}")
    require(len(rows) >= 1, "load matching case dataset must contain at least one case")
    return len(rows)


def main():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    product_schema = json.loads(PRODUCT_OBJECT_SCHEMA.read_text(encoding="utf-8"))
    require(product_schema.get("$schema", "").endswith("2020-12/schema"), "unexpected product-object schema dialect")
    require(product_schema.get("type") == "object" and product_schema.get("additionalProperties") is False,
            "product-object schema must be a closed object")
    product_required = set(product_schema.get("required", []))
    require({"link_id","object_model_id","object_model_version","object_code","manufacturer","product_family",
             "relationship_type","evidence_type","source_id","applicability_scope","confidence","review_status"} <= product_required,
            "product-object schema required fields incomplete")
    require(set(product_schema.get("properties", {}).get("relationship_type", {}).get("enum", [])) == PRODUCT_RELATIONS,
            "product-object schema relationship enum mismatch")
    parameter_schema = json.loads(PRODUCT_PARAMETER_SCHEMA.read_text(encoding="utf-8"))
    compatibility_schema = json.loads(MOTOR_DRIVE_COMPATIBILITY_SCHEMA.read_text(encoding="utf-8"))
    feedback_interface_schema = json.loads(FEEDBACK_BRAKE_INTERFACE_SCHEMA.read_text(encoding="utf-8"))
    require(feedback_interface_schema.get("$schema", "").endswith("2020-12/schema"), "unexpected feedback interface schema dialect")
    require(feedback_interface_schema.get("type") == "object" and feedback_interface_schema.get("additionalProperties") is False,
            "feedback interface schema must be a closed object")
    require(set(feedback_interface_schema.get("properties", {}).get("interface_category", {}).get("enum", [])) == FEEDBACK_INTERFACE_CATEGORIES,
            "feedback interface schema category enum mismatch")
    require(set(feedback_interface_schema.get("properties", {}).get("compatibility_relation", {}).get("enum", [])) == FEEDBACK_COMPATIBILITY_RELATIONS,
            "feedback interface schema relation enum mismatch")
    require(set(feedback_interface_schema.get("required", [])) >= {"interface_record_id","manufacturer","drive_family","motor_family","interface_category","source_id","review_status"},
            "feedback interface schema required fields incomplete")
    require(compatibility_schema.get("$schema", "").endswith("2020-12/schema"), "unexpected motor-drive compatibility schema dialect")
    require(compatibility_schema.get("type") == "object" and compatibility_schema.get("additionalProperties") is False,
            "motor-drive compatibility schema must be a closed object")
    require(set(compatibility_schema.get("properties", {}).get("compatibility_type", {}).get("enum", [])) == MOTOR_DRIVE_COMPATIBILITY_TYPES,
            "motor-drive compatibility schema enum mismatch")
    require(set(compatibility_schema.get("required", [])) >= {"pairing_id","manufacturer","drive_family","motor_family","compatibility_type","source_id","review_status"},
            "motor-drive compatibility schema required fields incomplete")
    require(parameter_schema.get("$schema", "").endswith("2020-12/schema"), "unexpected product parameter schema dialect")
    require(parameter_schema.get("type") == "object" and parameter_schema.get("additionalProperties") is False,
            "product parameter schema must be a closed object")
    parameter_required = set(parameter_schema.get("required", []))
    require({"parameter_record_id","manufacturer","product_family","product_model","identity_level","parameter_code",
             "parameter_label","condition","source_id","document_title","document_revision","pdf_page",
             "section_or_table","evidence_type","confidence","review_status","applicability_scope","notes"} <= parameter_required,
            "product parameter schema required fields incomplete")
    require(set(parameter_schema.get("properties", {}).get("identity_level", {}).get("enum", [])) == PRODUCT_PARAMETER_IDENTITIES,
            "product parameter schema identity-level enum mismatch")
    require(schema.get("$schema", "").endswith("2020-12/schema"), "unexpected schema dialect")
    require(schema.get("additionalProperties") is False, "root must reject additional properties")
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    require(fixture["record_type"] == "failure_event" and fixture["schema_version"] == "1.0.0", "fixture type/version mismatch")
    require(fixture["data_origin"] == "synthetic" and fixture["evidence_grade"] == "SYNTHETIC", "fixture must remain synthetic")
    require(fixture["event_id"].startswith("SYN-"), "fixture event ID must be synthetic")
    for filename, expected in TABLES.items():
        header, _ = read_rows(ROOT / "templates" / filename)
        require(header == expected, f"{filename}: header mismatch")
        require(len(header) == len(set(header)), f"{filename}: duplicate header")
    failure_header, _ = read_rows(ROOT / "templates/servo-fracas-failure-item-v1.csv")
    event_header, _ = read_rows(ROOT / "templates/servo-fracas-event-register-v1.csv")
    require(schema.get("$defs", {}).get("csv_event_columns", {}).get("const") == event_header,
            "Event Register CSV header differs from Schema csv_event_columns")
    require(schema.get("$defs", {}).get("csv_failure_item_columns", {}).get("const") == failure_header,
            "Failure Item CSV header differs from Schema csv_failure_item_columns")
    relations = fixture["relations"]
    for key in ("failure_item_ids","exposure_ids","activity_ids","corrective_action_ids","evidence_ids"):
        require(isinstance(relations.get(key), list), f"missing relation list {key}")
        require(all(x.startswith("SYN-") for x in relations[key]), f"non-synthetic relation in {key}")
    event_time = fixture["event_time"]
    stamps = [event_time.get(k) for k in ("detected_at","shutdown_at","verified_at","available_at")]
    parsed = [datetime.fromisoformat(x.replace("Z","+00:00")) for x in stamps if x]
    require(parsed == sorted(parsed), "fixture event timestamps are not ordered")
    registered = source_ids()
    taxonomy = validate_taxonomy(registered)
    validate_vendor_mapping(taxonomy, registered)
    object_hierarchy = validate_object_hierarchy(registered)
    validate_event_component_objects(fixture, object_hierarchy)
    validate_failure_item_taxonomy(taxonomy, object_hierarchy)
    validate_failure_item_example(object_hierarchy)
    validate_cross_vendor_relations(taxonomy, registered)
    product_link_count = validate_product_object_bom_links(object_hierarchy, registered)
    product_parameter_count = validate_product_parameter_evidence(registered)
    motor_drive_pairing_count = validate_motor_drive_compatibility(registered)
    feedback_interface_count = validate_feedback_brake_interfaces(registered)
    load_matching_case_count = validate_load_matching_cases(registered)
    validate_fmea_links(taxonomy)
    print(f"PASS: FRACAS schema/fixture/tables; taxonomy identities/parents/sources; vendor mapping scope/targets; object hierarchy parent/cycle/source integrity; FRACAS Event and Failure Item component-object references; cross-vendor semantic relations; {product_link_count} product/object/BOM links; {product_parameter_count} product parameter evidence rows; {motor_drive_pairing_count} motor-drive compatibility pairings; {feedback_interface_count} feedback/brake/cable interface records; {load_matching_case_count} servo load matching cases; FMEA links; Failure Item taxonomy references")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)

# 56.204: categorical text parameters may legitimately have no physical unit.
