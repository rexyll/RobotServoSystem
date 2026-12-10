#!/usr/bin/env python3
"""Multi-node lumped-parameter thermal network simulator for electric motors."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


EVIDENCE_TYPES = {
    "synthetic_calculation", "manufacturer_documentation", "measured",
    "estimated", "identified"
}
AMBIENT_NODE = "ambient"


def _num(obj: dict, key: str, *, minimum=None, exclusive_minimum=False):
    value = obj.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} must be a JSON number")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{key} must be finite")
    if minimum is not None:
        if exclusive_minimum and value <= minimum:
            raise ValueError(f"{key} must be > {minimum}")
        if not exclusive_minimum and value < minimum:
            raise ValueError(f"{key} must be >= {minimum}")
    return value


def _solve(matrix, rhs):
    """Dense Gaussian elimination with partial pivoting; intended for small LPTNs."""
    n = len(rhs)
    a = [list(map(float, row)) + [float(rhs[i])] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda row: abs(a[row][col]))
        if abs(a[pivot][col]) < 1e-14:
            raise ValueError("thermal network matrix is singular")
        a[col], a[pivot] = a[pivot], a[col]
        scale = a[col][col]
        for j in range(col, n + 1):
            a[col][j] /= scale
        for row in range(col + 1, n):
            factor = a[row][col]
            if factor:
                for j in range(col, n + 1):
                    a[row][j] -= factor * a[col][j]
    result = [0.0] * n
    for row in range(n - 1, -1, -1):
        result[row] = a[row][n] - sum(a[row][j] * result[j] for j in range(row + 1, n))
    return result


def _normalize_case(case):
    if not isinstance(case, dict):
        raise ValueError("input must be one JSON object")
    if case.get("evidence_type") not in EVIDENCE_TYPES:
        raise ValueError("evidence_type must identify the model parameter evidence class")
    ambient = _num(case, "ambient_temperature_c")
    step = _num(case, "integration_step_s", minimum=0.0, exclusive_minimum=True)
    max_cycles = case.get("max_cycle_count", 10000)
    if isinstance(max_cycles, bool) or not isinstance(max_cycles, int) or max_cycles < 1:
        raise ValueError("max_cycle_count must be a positive integer")
    tolerance = _num(case, "periodic_convergence_tolerance_c", minimum=0.0)
    if tolerance <= 0:
        raise ValueError("periodic_convergence_tolerance_c must be > 0")

    raw_nodes = case.get("nodes")
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise ValueError("nodes must be a non-empty array")
    nodes = []
    index = {}
    for node in raw_nodes:
        if not isinstance(node, dict):
            raise ValueError("each node must be an object")
        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id or node_id == AMBIENT_NODE or node_id in index:
            raise ValueError("node ids must be unique non-empty strings and cannot be 'ambient'")
        cap = _num(node, "heat_capacity_j_per_k", minimum=0.0, exclusive_minimum=True)
        initial = _num(node, "initial_temperature_c")
        index[node_id] = len(nodes)
        nodes.append({"id": node_id, "heat_capacity_j_per_k": cap, "initial_temperature_c": initial})

    raw_edges = case.get("edges")
    if not isinstance(raw_edges, list) or not raw_edges:
        raise ValueError("edges must be a non-empty array")
    edges = []
    edge_ids = set()
    pairs = set()
    adjacency = {node["id"]: set() for node in nodes}
    for edge in raw_edges:
        if not isinstance(edge, dict):
            raise ValueError("each edge must be an object")
        edge_id, a, b = edge.get("id"), edge.get("node_a"), edge.get("node_b")
        if not isinstance(edge_id, str) or not edge_id or edge_id in edge_ids:
            raise ValueError("edge ids must be unique non-empty strings")
        if a not in index or (b not in index and b != AMBIENT_NODE) or a == b:
            raise ValueError(f"edge {edge_id} references an unknown node or invalid endpoint")
        pair = tuple(sorted((a, b)))
        if pair in pairs:
            raise ValueError(f"duplicate thermal edge: {pair}")
        resistance = _num(edge, "thermal_resistance_k_per_w", minimum=0.0, exclusive_minimum=True)
        edge_ids.add(edge_id)
        pairs.add(pair)
        edges.append({"id": edge_id, "node_a": a, "node_b": b,
                      "conductance_w_per_k": 1.0 / resistance,
                      "thermal_resistance_k_per_w": resistance})
        adjacency[a].add(b)
        if b != AMBIENT_NODE:
            adjacency[b].add(a)

    # Every modeled node must have a heat-conduction path to ambient.
    reached = set()
    stack = [AMBIENT_NODE]
    while stack:
        current = stack.pop()
        if current in reached:
            continue
        reached.add(current)
        for node_id, neighbors in adjacency.items():
            if current in neighbors and node_id not in reached:
                stack.append(node_id)
    disconnected = set(index) - reached
    if disconnected:
        raise ValueError(f"nodes lack a conduction path to ambient: {sorted(disconnected)}")

    raw_segments = case.get("loss_segments")
    if not isinstance(raw_segments, list) or not raw_segments:
        raise ValueError("loss_segments must be a non-empty array")
    segments = []
    for seg_index, segment in enumerate(raw_segments):
        if not isinstance(segment, dict):
            raise ValueError("each loss segment must be an object")
        duration = _num(segment, "duration_s", minimum=0.0, exclusive_minimum=True)
        components = segment.get("loss_components")
        if not isinstance(components, list):
            raise ValueError(f"loss_segments[{seg_index}].loss_components must be an array")
        powers = [0.0] * len(nodes)
        components_out = []
        for component in components:
            if not isinstance(component, dict):
                raise ValueError("loss component must be an object")
            name = component.get("component")
            if not isinstance(name, str) or not name:
                raise ValueError("loss component requires a non-empty component label")
            power = _num(component, "power_w", minimum=0.0)
            node_id = component.get("thermal_node_id")
            if node_id is not None and node_id not in index:
                raise ValueError(f"loss component {name} references unknown thermal node {node_id}")
            evidence = component.get("evidence_type")
            if evidence not in EVIDENCE_TYPES:
                raise ValueError(f"loss component {name} requires a valid evidence_type")
            uncertainty = component.get("uncertainty_percent")
            if uncertainty is not None:
                if isinstance(uncertainty, bool) or not isinstance(uncertainty, (int, float)) or not math.isfinite(float(uncertainty)) or uncertainty < 0:
                    raise ValueError(f"loss component {name} uncertainty_percent must be finite and >= 0")
                uncertainty = float(uncertainty)
            if node_id is not None:
                powers[index[node_id]] += power
            components_out.append({
                "component": name, "thermal_node_id": node_id, "power_w": power,
                "evidence_type": evidence, "source_ref": component.get("source_ref"),
                "uncertainty_percent": uncertainty
            })
        segments.append({
            "segment": str(segment.get("segment", f"segment_{seg_index}")),
            "duration_s": duration, "powers_w": powers,
            "loss_components": components_out
        })
    return ambient, step, max_cycles, tolerance, nodes, index, edges, segments


def _advance(nodes, edges, previous, powers, ambient_c, dt):
    n = len(nodes)
    matrix = [[0.0] * n for _ in range(n)]
    rhs = [0.0] * n
    for i, node in enumerate(nodes):
        cap_over_dt = node["heat_capacity_j_per_k"] / dt
        matrix[i][i] = cap_over_dt
        rhs[i] = cap_over_dt * previous[i] + powers[i]
    for edge in edges:
        a = edge["node_a"]
        ia = next(i for i, node in enumerate(nodes) if node["id"] == a)
        conductance = edge["conductance_w_per_k"]
        b = edge["node_b"]
        if b == AMBIENT_NODE:
            matrix[ia][ia] += conductance
            rhs[ia] += conductance * ambient_c
        else:
            ib = next(i for i, node in enumerate(nodes) if node["id"] == b)
            matrix[ia][ia] += conductance
            matrix[ib][ib] += conductance
            matrix[ia][ib] -= conductance
            matrix[ib][ia] -= conductance
    return _solve(matrix, rhs)


def calculate_lptn_case(case: dict) -> dict:
    ambient, step, max_cycles, tolerance, nodes, index, edges, segments = _normalize_case(case)
    temperature = [n["initial_temperature_c"] for n in nodes]
    converged = False
    final_trace = []
    cycle_start = list(temperature)
    peak = list(temperature)
    cycles_simulated = 0

    for cycle in range(1, max_cycles + 1):
        cycle_start = list(temperature)
        trace = []
        peak = list(temperature)
        elapsed = 0.0
        for segment in segments:
            start = list(temperature)
            substeps = max(1, math.ceil(segment["duration_s"] / step))
            dt = segment["duration_s"] / substeps
            for _ in range(substeps):
                temperature = _advance(nodes, edges, temperature, segment["powers_w"], ambient, dt)
                peak = [max(old, new) for old, new in zip(peak, temperature)]
            elapsed += segment["duration_s"]
            trace.append({
                "segment": segment["segment"], "time_end_s": elapsed,
                "duration_s": segment["duration_s"],
                "loss_components": segment["loss_components"],
                "temperature_start_c": {n["id"]: t for n, t in zip(nodes, start)},
                "temperature_end_c": {n["id"]: t for n, t in zip(nodes, temperature)}
            })
        cycles_simulated = cycle
        final_trace = trace
        if max(abs(a - b) for a, b in zip(temperature, cycle_start)) <= tolerance:
            converged = True
            break

    cycle_time = sum(s["duration_s"] for s in segments)
    component_energy = {}
    unallocated_energy = 0.0
    for segment in segments:
        for component in segment["loss_components"]:
            energy = component["power_w"] * segment["duration_s"]
            component_energy[component["component"]] = component_energy.get(component["component"], 0.0) + energy
            if component["thermal_node_id"] is None:
                unallocated_energy += energy

    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "model": "MULTI_NODE_LUMPED_PARAMETER_THERMAL_NETWORK",
        "evidence_type": case["evidence_type"],
        "node_count": len(nodes), "thermal_edge_count": len(edges),
        "nodes": [{"id": n["id"], "heat_capacity_j_per_k": n["heat_capacity_j_per_k"],
                   "initial_temperature_c": n["initial_temperature_c"]} for n in nodes],
        "edges": [{"id": e["id"], "node_a": e["node_a"], "node_b": e["node_b"],
                   "thermal_resistance_k_per_w": e["thermal_resistance_k_per_w"],
                   "thermal_conductance_w_per_k": e["conductance_w_per_k"]} for e in edges],
        "cycle_time_s": cycle_time,
        "cycles_simulated": cycles_simulated,
        "periodic_steady_state_reached": converged,
        "periodic_convergence_tolerance_c": tolerance,
        "cycle_start_temperature_c": {n["id"]: t for n, t in zip(nodes, cycle_start)},
        "cycle_end_temperature_c": {n["id"]: t for n, t in zip(nodes, temperature)},
        "peak_temperature_final_cycle_c": {n["id"]: t for n, t in zip(nodes, peak)},
        "loss_energy_by_component_j_per_cycle": component_energy,
        "unallocated_loss_energy_j_per_cycle": unallocated_energy,
        "temperature_trace_final_cycle": final_trace,
        "verdict": "NOT_A_MOTOR_RATING_OR_CONTINUOUS_DUTY_VERDICT",
        "limitations": [
            "Linear, constant-parameter thermal network; radiation, temperature-varying convection/contact resistance and airflow dynamics are omitted.",
            "Thermal capacitances and resistances are caller-supplied; this simulator does not identify them.",
            "Each loss component is injected at its explicitly assigned thermal node; an unassigned component is reported but excluded from the thermal solve.",
            "Converter/inverter losses must not be injected into the motor network unless a corresponding drive node and physical thermal path are explicitly modeled.",
            "Losses are piecewise constant in each segment; temperature feedback of copper loss is not computed here.",
            "No insulation, magnet, bearing, lubricant, encoder or drive temperature rating is inferred; compare each node with product-specific limits outside this model.",
            "No calibration, hardware test, HIL, safety approval or product qualification is implied by synthetic simulation."
        ]
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = calculate_lptn_case(case)
        rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.write_text(rendered, encoding="utf-8")
        else:
            print(rendered, end="")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
