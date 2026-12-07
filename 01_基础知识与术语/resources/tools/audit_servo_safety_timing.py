#!/usr/bin/env python3
"""Audit multi-axis safety-stop timing budgets and resolve project-defined stop priorities.

This helper checks traceability and arithmetic. It does not calculate certified
drive response times, mechanical stopping distances, PL, SIL or PFH, and it does
not select a safe stop profile for a machine.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Iterable, Mapping, Sequence

TIMING_COLUMNS = {
    "system_safety_function_id", "measure_kind", "path_id", "axis_id",
    "required_terminal_state", "sequence_order", "concurrency_group",
    "stage_id", "stage_name", "component_id", "stage_max_ms",
    "requirement_limit_ms", "operating_corner_id", "data_basis",
    "evidence_id", "configuration_id",
}
POLICY_COLUMNS = {
    "system_safety_function_id", "request_id", "priority_rank",
    "stop_profile", "scope", "conflict_domain",
    "conflict_resolution_profile", "reset_condition", "srs_action_ref",
    "configuration_id", "evidence_id", "review_status",
}
VALID_MEASURES = {"safety-response", "physical-standstill", "mechanical-hold"}
SYNTHETIC_BASES = {"synthetic", "engineering-estimate", "assumed", "tbd", ""}
INVALID_TEXT = {"", "tbd", "unknown", "pending", "n/a"}


def _is_unset(value: object) -> bool:
    normalized = _text(value).lower()
    return normalized in INVALID_TEXT or normalized.startswith("tbd")


class SafetyDecisionRequired(ValueError):
    """Raised when simultaneous requests have no approved conflict policy."""


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def _number(value: object, field: str, *, allow_zero: bool = True) -> float:
    try:
        parsed = float(_text(value))
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be numeric") from None
    if not math.isfinite(parsed):
        raise ValueError(f"{field} must be finite")
    if parsed < 0 or (not allow_zero and parsed == 0):
        comparator = ">= 0" if allow_zero else "> 0"
        raise ValueError(f"{field} must be {comparator}")
    return parsed


def _missing_columns(rows: Sequence[Mapping[str, str]], required: set[str]) -> list[str]:
    if not rows:
        return sorted(required)
    return sorted(required - set(rows[0].keys()))


def audit_timing_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    """Calculate serial sums, concurrent maxima and the slowest required axis path.

    Rows with the same function, measure, operating corner, path and
    sequence_order are treated as concurrent operations that must all complete;
    their duration is the maximum stage time. Different sequence_order values
    are serial and are summed. Different axis paths are parallel, so the group
    bound is the slowest required path, not the sum or average of axis times.
    """
    materialized = list(rows)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    groups: dict[tuple[str, str, str], dict[str, list[dict[str, object]]]] = defaultdict(
        lambda: defaultdict(list)
    )

    def add(target: list[dict[str, str]], code: str, row: Mapping[str, str], message: str) -> None:
        target.append({
            "code": code,
            "path_id": _text(row.get("path_id")),
            "stage_id": _text(row.get("stage_id")),
            "message": message,
        })

    if not materialized:
        return {
            "ok": False, "row_count": 0, "path_results": [], "summary": [],
            "errors": [{"code": "EMPTY_TIMING_BUDGET", "path_id": "", "stage_id": "", "message": "No timing rows found"}],
            "warnings": [],
        }

    missing = _missing_columns(materialized, TIMING_COLUMNS)
    if missing:
        return {
            "ok": False, "row_count": len(materialized), "path_results": [], "summary": [],
            "errors": [{"code": "MISSING_COLUMNS", "path_id": "", "stage_id": "", "message": f"Missing columns: {missing}"}],
            "warnings": [],
        }

    seen_stages: set[tuple[str, str, str, str]] = set()
    for row in materialized:
        sf = _text(row.get("system_safety_function_id"))
        measure = _text(row.get("measure_kind"))
        path_id = _text(row.get("path_id"))
        axis = _text(row.get("axis_id"))
        terminal = _text(row.get("required_terminal_state"))
        stage_id = _text(row.get("stage_id"))
        component = _text(row.get("component_id"))
        corner = _text(row.get("operating_corner_id"))
        if not all((sf, measure, path_id, axis, terminal, stage_id, component, corner)):
            add(errors, "MISSING_IDENTITY", row, "function, measure, path, axis, terminal state, stage, component and operating corner are required")
            continue
        if measure not in VALID_MEASURES:
            add(errors, "INVALID_MEASURE_KIND", row, f"measure_kind must be one of {sorted(VALID_MEASURES)}")
            continue
        try:
            order = int(_text(row.get("sequence_order")))
            if order < 1:
                raise ValueError
        except (TypeError, ValueError):
            add(errors, "INVALID_SEQUENCE_ORDER", row, "sequence_order must be a positive integer")
            continue
        try:
            stage_ms = _number(row.get("stage_max_ms"), "stage_max_ms")
            limit_ms = _number(row.get("requirement_limit_ms"), "requirement_limit_ms", allow_zero=False)
        except ValueError as exc:
            add(errors, "INVALID_TIME_VALUE", row, str(exc))
            continue
        concurrency = _text(row.get("concurrency_group"))
        if not concurrency:
            add(errors, "MISSING_CONCURRENCY_GROUP", row, "concurrency_group must identify a serial stage or documented parallel set")
            continue

        stage_key = (sf, measure, path_id, stage_id)
        if stage_key in seen_stages:
            add(errors, "DUPLICATE_STAGE_ID", row, f"stage_id {stage_id} is duplicated in this path and measure")
            continue
        seen_stages.add(stage_key)

        basis = _text(row.get("data_basis")).lower()
        evidence = _text(row.get("evidence_id"))
        config = _text(row.get("configuration_id"))
        if basis in SYNTHETIC_BASES:
            add(warnings, "NON_VALIDATED_TIME_BASIS", row, f"data_basis={basis or 'empty'} is not measured/certified evidence")
        if evidence.lower() in INVALID_TEXT:
            add(warnings, "MISSING_TIME_EVIDENCE", row, "evidence_id is empty/TBD; attach certificate, manual, calculation or validated measurement")
        if config.lower() in INVALID_TEXT:
            add(warnings, "MISSING_CONFIGURATION_ID", row, "configuration_id is empty/TBD; bind timing to actual HW/FW/parameter/network configuration")

        groups[(sf, measure, corner)][path_id].append({
            "row": row, "order": order, "concurrency": concurrency,
            "stage_ms": stage_ms, "limit_ms": limit_ms,
            "terminal": terminal, "axis": axis,
        })

    path_results: list[dict[str, object]] = []
    summaries: list[dict[str, object]] = []
    for (sf, measure, corner), paths in sorted(groups.items()):
        group_start = len(path_results)
        for path_id, items in sorted(paths.items()):
            by_order: dict[int, list[dict[str, object]]] = defaultdict(list)
            for item in items:
                by_order[int(item["order"])].append(item)

            limits = {float(item["limit_ms"]) for item in items}
            terminals = {str(item["terminal"]) for item in items}
            axes = {str(item["axis"]) for item in items}
            if len(limits) != 1:
                add(errors, "INCONSISTENT_PATH_LIMIT", items[0]["row"], "all stages in a path must carry the same requirement_limit_ms")
            if len(terminals) != 1:
                add(errors, "INCONSISTENT_TERMINAL_STATE", items[0]["row"], "all stages in a path must declare the same required_terminal_state")
            if len(axes) != 1:
                add(errors, "INCONSISTENT_AXIS_ID", items[0]["row"], "all stages in a path must refer to the same axis_id")

            total = 0.0
            sequence_groups: list[dict[str, object]] = []
            for order, ordered_items in sorted(by_order.items()):
                concurrency_ids = {str(item["concurrency"]) for item in ordered_items}
                if len(concurrency_ids) != 1:
                    add(errors, "AMBIGUOUS_PARALLEL_GROUP", ordered_items[0]["row"], "stages at the same sequence_order must share one concurrency_group; use different sequence_order for serial stages")
                max_ms = max(float(item["stage_ms"]) for item in ordered_items)
                total += max_ms
                sequence_groups.append({
                    "sequence_order": order,
                    "concurrency_group": next(iter(concurrency_ids)) if concurrency_ids else "",
                    "stage_count": len(ordered_items),
                    "parallel_group_max_ms": max_ms,
                })

            limit = next(iter(limits)) if len(limits) == 1 else None
            within = bool(limit is not None and total <= limit)
            if limit is not None and not within:
                add(errors, "TIME_BUDGET_EXCEEDED", items[0]["row"], f"path total {total:.6g} ms exceeds limit {limit:.6g} ms")
            path_results.append({
                "system_safety_function_id": sf,
                "measure_kind": measure,
                "operating_corner_id": corner,
                "path_id": path_id,
                "axis_id": next(iter(axes)) if len(axes) == 1 else "INCONSISTENT",
                "required_terminal_state": next(iter(terminals)) if len(terminals) == 1 else "INCONSISTENT",
                "path_total_ms": total,
                "requirement_limit_ms": limit,
                "margin_ms": (limit - total) if limit is not None else None,
                "within_limit": within,
                "sequence_groups": sequence_groups,
            })

        current_paths = path_results[group_start:]
        critical = max(current_paths, key=lambda item: float(item["path_total_ms"]))
        limits = {p["requirement_limit_ms"] for p in current_paths}
        limit = next(iter(limits)) if len(limits) == 1 else None
        worst = float(critical["path_total_ms"])
        within = bool(limit is not None and worst <= float(limit))
        summaries.append({
            "system_safety_function_id": sf,
            "measure_kind": measure,
            "operating_corner_id": corner,
            "critical_path_id": critical["path_id"],
            "critical_axis_id": critical["axis_id"],
            "worst_path_time_ms": worst,
            "requirement_limit_ms": limit,
            "margin_ms": (float(limit) - worst) if limit is not None else None,
            "within_limit": within,
            "combination_rule": "maximum required parallel path; do not sum or average axis paths",
        })

    return {
        "ok": not errors,
        "row_count": len(materialized),
        "path_results": path_results,
        "summary": summaries,
        "errors": errors,
        "warnings": warnings,
    }


def audit_policy_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    """Validate project-defined request-to-stop-profile mappings.

    Lower numeric priority_rank means higher project priority. No universal
    priority order is imposed. Same-rank conflicting profiles should have one
    explicitly approved conflict_resolution_profile.
    """
    materialized = list(rows)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    indexed: dict[tuple[str, str], dict[str, str]] = {}
    if not materialized:
        return {"ok": False, "row_count": 0, "errors": [{"code": "EMPTY_POLICY", "request_id": "", "message": "No policy rows found"}], "warnings": []}

    missing = _missing_columns(materialized, POLICY_COLUMNS)
    if missing:
        return {"ok": False, "row_count": len(materialized), "errors": [{"code": "MISSING_COLUMNS", "request_id": "", "message": f"Missing columns: {missing}"}], "warnings": []}

    for row in materialized:
        sf = _text(row.get("system_safety_function_id"))
        request = _text(row.get("request_id"))
        profile = _text(row.get("stop_profile"))
        scope = _text(row.get("scope"))
        try:
            rank = int(_text(row.get("priority_rank")))
            if rank < 1:
                raise ValueError
        except (TypeError, ValueError):
            errors.append({"code": "INVALID_PRIORITY_RANK", "request_id": request, "message": "priority_rank must be a positive integer; lower value means higher project priority"})
            continue
        if not sf or not request or not profile or not scope:
            errors.append({"code": "MISSING_POLICY_IDENTITY", "request_id": request, "message": "function, request, profile and scope are required"})
            continue
        key = (sf, request)
        if key in indexed:
            errors.append({"code": "DUPLICATE_REQUEST_ID", "request_id": request, "message": f"request {request} is duplicated within {sf}"})
            continue
        indexed[key] = dict(row)
        if _text(row.get("srs_action_ref")).lower() in INVALID_TEXT:
            warnings.append({"code": "MISSING_SRS_ACTION_REF", "request_id": request, "message": "request has no traceable SRS action reference"})
        if _text(row.get("evidence_id")).lower() in INVALID_TEXT:
            warnings.append({"code": "MISSING_POLICY_EVIDENCE", "request_id": request, "message": "no controlled safety manual/certificate/validation evidence is linked"})
        if _text(row.get("review_status")).lower() not in {"approved", "validated", "released"}:
            warnings.append({"code": "POLICY_NOT_APPROVED", "request_id": request, "message": "profile mapping has not been marked approved/released"})

    rank_profiles: dict[tuple[str, str, int], list[dict[str, str]]] = defaultdict(list)
    for (sf, request_id), row in indexed.items():
        rank_profiles[(sf, _text(row.get("scope")), int(_text(row.get("priority_rank"))))].append(row)
    for (sf, scope, rank), tied in rank_profiles.items():
        profiles = {_text(row.get("stop_profile")) for row in tied}
        if len(profiles) > 1:
            fallbacks = {_text(row.get("conflict_resolution_profile")) for row in tied}
            if len(fallbacks) != 1 or _is_unset(next(iter(fallbacks))):
                warnings.append({
                    "code": "RANK_TIE_WITHOUT_CONFLICT_PROFILE",
                    "request_id": ",".join(_text(row.get("request_id")) for row in tied),
                    "message": f"same-rank requests in {sf}/{scope}/rank={rank} select different profiles and have no common approved conflict profile",
                })

    return {"ok": not errors, "row_count": len(materialized), "request_count": len(indexed), "errors": errors, "warnings": warnings}


def resolve_stop_profile(
    active_request_ids: Iterable[str],
    policy_rows: Iterable[Mapping[str, str]],
    *,
    latched_request_ids: Iterable[str] = (),
) -> dict[str, object] | None:
    """Resolve simultaneous demands using a project-approved policy.

    Previously latched requests are unioned with new active requests so that a
    later lower-priority demand cannot silently downgrade the selected profile.
    """
    policy = list(policy_rows)
    index: dict[str, dict[str, str]] = {}
    for row in policy:
        request = _text(row.get("request_id"))
        if not request:
            raise ValueError("policy row has an empty request_id")
        if request in index:
            raise ValueError(f"duplicate request_id in resolver policy: {request}")
        index[request] = dict(row)

    selected = {_text(x) for x in active_request_ids if _text(x)}
    selected |= {_text(x) for x in latched_request_ids if _text(x)}
    if not selected:
        return None
    unknown = sorted(selected - set(index))
    if unknown:
        raise ValueError(f"active or latched requests are missing from policy: {unknown}")

    candidates = [index[request] for request in selected]
    for row in candidates:
        if _text(row.get("review_status")).lower() not in {"approved", "validated", "released"}:
            raise SafetyDecisionRequired(f"request {_text(row.get('request_id'))} profile mapping is not approved/released")
        if _is_unset(row.get("srs_action_ref")) or _is_unset(row.get("evidence_id")) or _is_unset(row.get("configuration_id")):
            raise SafetyDecisionRequired(f"request {_text(row.get('request_id'))} lacks SRS/evidence/configuration traceability")
        if not _text(row.get("system_safety_function_id")) or _is_unset(row.get("stop_profile")):
            raise ValueError(f"request {_text(row.get('request_id'))} has incomplete policy data")
        try:
            rank = int(_text(row.get("priority_rank")))
            if rank < 1:
                raise ValueError
        except ValueError:
            raise ValueError(f"request {_text(row.get('request_id'))} has invalid priority_rank") from None
    functions = {_text(row.get("system_safety_function_id")) for row in candidates}
    scopes = {_text(row.get("scope")) for row in candidates}
    if len(functions) != 1 or len(scopes) != 1:
        raise SafetyDecisionRequired("requests span multiple SRS functions/scopes; resolve them through a machine-level safety policy")

    highest = min(int(_text(row.get("priority_rank"))) for row in candidates)
    top = [row for row in candidates if int(_text(row.get("priority_rank"))) == highest]
    profiles = {_text(row.get("stop_profile")) for row in top}
    conflict = len(profiles) > 1
    if conflict:
        fallbacks = {_text(row.get("conflict_resolution_profile")) for row in top}
        if len(fallbacks) != 1 or next(iter(fallbacks)).lower() in INVALID_TEXT:
            raise SafetyDecisionRequired("same-rank simultaneous requests conflict; no common approved conflict_resolution_profile is configured")
        profile = next(iter(fallbacks))
    else:
        profile = next(iter(profiles))

    return {
        "system_safety_function_id": next(iter(functions)),
        "scope": next(iter(scopes)),
        "priority_rank": highest,
        "selected_profile": profile,
        "selected_request_ids": sorted(_text(row.get("request_id")) for row in top),
        "all_latched_request_ids": sorted(selected),
        "conflict_resolution_used": conflict,
        "reset_allowed_automatically": False,
        "note": "Profile mapping is project-specific; this is not a standards-prescribed priority order.",
    }


def audit_csv(path: Path, mode: str) -> dict[str, object]:
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    return audit_timing_rows(rows) if mode == "timing" else audit_policy_rows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("timing", "policy"))
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--strict", action="store_true", help="return non-zero when warnings exist")
    args = parser.parse_args()
    report = audit_csv(args.csv_file, args.mode)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report.get("ok", False):
        return 2
    if args.strict and report.get("warnings"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
