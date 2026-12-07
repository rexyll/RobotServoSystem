#!/usr/bin/env python3
"""Audit a multi-axis safety dependency ledger for boundary and counting errors.

This helper checks project data quality. It is not a PL/SIL/PFH calculator and
does not decide whether a component or architecture is functionally safe.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Iterable

REQUIRED_COLUMNS = {
    "system_safety_function_id", "item_id", "physical_component_id",
    "boundary_id", "parent_item_id", "axis_scope", "shared_across_axes",
    "count_in_system_function", "included_in_parent_boundary",
    "dependency_class", "quantitative_method", "ccf_assessment_id",
}
YES = {"yes", "true", "1", "y"}
NO = {"no", "false", "0", "n"}
TBD = {"tbd", "unknown", "pending", ""}
ALLOWED_SCOPES = {"shared", "axis-specific", "group", "machine-wide"}


def _normal(value: str) -> str:
    return (value or "").strip().lower()


def _is_yes(value: str) -> bool:
    return _normal(value) in YES


def audit_rows(rows: Iterable[dict[str, str]]) -> dict[str, object]:
    materialized = list(rows)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    item_map: dict[tuple[str, str], dict[str, str]] = {}
    counted_components: dict[tuple[str, str], list[str]] = defaultdict(list)

    def add(target: list[dict[str, str]], code: str, row: dict[str, str], message: str) -> None:
        target.append({"code": code, "item_id": row.get("item_id", ""), "message": message})

    if not materialized:
        return {
            "ok": False,
            "row_count": 0,
            "errors": [{"code": "EMPTY_LEDGER", "item_id": "", "message": "No ledger rows found"}],
            "warnings": [],
        }

    for row in materialized:
        sf = (row.get("system_safety_function_id") or "").strip()
        item = (row.get("item_id") or "").strip()
        physical = (row.get("physical_component_id") or "").strip()
        if not sf or not item or not physical:
            add(errors, "MISSING_IDENTITY", row, "system function, item and physical component IDs are required")
            continue

        key = (sf, item)
        if key in item_map:
            add(errors, "DUPLICATE_ITEM_ID", row, f"item ID {item} occurs more than once in {sf}")
        else:
            item_map[key] = row

        count_flag = _normal(row.get("count_in_system_function", ""))
        if count_flag not in YES | NO | TBD:
            add(errors, "INVALID_COUNT_FLAG", row, "count_in_system_function must be yes, no or TBD")
        if _is_yes(row.get("count_in_system_function", "")):
            counted_components[(sf, physical)].append(item)

        scope = _normal(row.get("axis_scope", ""))
        shared = _is_yes(row.get("shared_across_axes", ""))
        if scope not in ALLOWED_SCOPES:
            add(errors, "INVALID_AXIS_SCOPE", row, f"axis_scope must be one of {sorted(ALLOWED_SCOPES)}")
        if shared and scope != "shared":
            add(errors, "SHARED_SCOPE_MISMATCH", row, "shared_across_axes=yes requires axis_scope=shared")

        included = _is_yes(row.get("included_in_parent_boundary", ""))
        parent_item = (row.get("parent_item_id") or "").strip()
        counted = _is_yes(row.get("count_in_system_function", ""))
        if included and counted:
            add(errors, "NESTED_DOUBLE_COUNT", row, "child is inside parent boundary and must not also be counted independently")
        if included and not parent_item:
            add(errors, "MISSING_PARENT_ITEM", row, "included item must name parent_item_id")
        if not included and parent_item:
            add(warnings, "UNUSED_PARENT_REFERENCE", row, "parent_item_id is set but included_in_parent_boundary is not yes")

        method = _normal(row.get("quantitative_method", ""))
        dependency = _normal(row.get("dependency_class", ""))
        ccf_id = _normal(row.get("ccf_assessment_id", ""))
        if counted and method in TBD:
            add(warnings, "MISSING_QUANT_METHOD", row, "counted item has no quantitative method selected")
        if counted and _normal(row.get("quantitative_value", "")) in TBD:
            add(warnings, "MISSING_QUANT_VALUE", row, "counted item has no quantitative value; keep TBD until evidence exists")
        if dependency == "black-channel-transport" and counted:
            add(warnings, "BLACK_CHANNEL_COUNTED", row, "ordinary black-channel transport is counted as a safety subsystem; justify this against selected standard and FSoE boundary")
        if dependency == "redundant-channel-group" and ccf_id in TBD:
            add(warnings, "CCF_ASSESSMENT_MISSING", row, "redundant channel group has no subsystem-specific CCF assessment ID")
        if dependency == "systematic-common-cause" and ("beta" in method or "β" in method):
            add(errors, "SYSTEMATIC_AS_BETA", row, "systematic software/configuration/procedure failures must not be represented only as random-hardware beta factor")
        if count_flag in TBD:
            add(warnings, "COUNT_DECISION_PENDING", row, "count decision unresolved; assess SRS effect and actual subsystem boundary")

    for (sf, physical), item_ids in counted_components.items():
        if len(item_ids) > 1:
            row = next(r for r in materialized if (r.get("system_safety_function_id", "").strip(), r.get("physical_component_id", "").strip()) == (sf, physical))
            add(errors, "DUPLICATE_COUNTED_COMPONENT", row, f"physical component {physical} is counted {len(item_ids)} times in {sf}: {', '.join(item_ids)}")

    for row in materialized:
        if not _is_yes(row.get("included_in_parent_boundary", "")):
            continue
        sf = (row.get("system_safety_function_id") or "").strip()
        parent_item = (row.get("parent_item_id") or "").strip()
        parent = item_map.get((sf, parent_item))
        if parent_item and parent is None:
            add(errors, "PARENT_NOT_FOUND", row, f"parent item {parent_item} does not exist in the same system safety function")
        elif parent is not None and not _is_yes(parent.get("count_in_system_function", "")):
            add(errors, "PARENT_NOT_COUNTED", row, f"parent item {parent_item} is not counted in the system function")

    return {
        "ok": not errors,
        "row_count": len(materialized),
        "counted_physical_component_groups": sum(1 for value in counted_components.values() if value),
        "errors": errors,
        "warnings": warnings,
    }


def audit_csv(path: Path) -> dict[str, object]:
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        missing = sorted(REQUIRED_COLUMNS - set(reader.fieldnames or []))
        if missing:
            return {
                "ok": False,
                "row_count": 0,
                "errors": [{"code": "MISSING_COLUMNS", "item_id": "", "message": f"Missing required columns: {missing}"}],
                "warnings": [],
            }
        return audit_rows(reader)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path, help="shared subsystem ledger CSV")
    parser.add_argument("--strict", action="store_true", help="also return non-zero when warnings exist")
    args = parser.parse_args()
    report = audit_csv(args.csv_file)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["ok"]:
        return 2
    if args.strict and report["warnings"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
