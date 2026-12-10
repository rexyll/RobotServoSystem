#!/usr/bin/env python3
"""Non-negative thermal-conductance identification for a fixed-topology LPTN."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def _number(value, name, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"{name} must be a finite JSON number")
    value = float(value)
    if positive and value <= 0:
        raise ValueError(f"{name} must be > 0")
    return value


def _jacobi_eigenvalues(matrix):
    a = [row[:] for row in matrix]
    n = len(a)
    if n == 1:
        return [a[0][0]]
    for _ in range(max(1, 100 * n * n)):
        p, q, largest = 0, 1, 0.0
        for i in range(n):
            for j in range(i + 1, n):
                if abs(a[i][j]) > largest:
                    p, q, largest = i, j, abs(a[i][j])
        if largest < 1e-13:
            break
        apq = a[p][q]
        tau = (a[q][q] - a[p][p]) / (2.0 * apq)
        t = (1.0 if tau >= 0 else -1.0) / (abs(tau) + math.sqrt(1.0 + tau * tau))
        c = 1.0 / math.sqrt(1.0 + t * t)
        s = t * c
        app, aqq = a[p][p], a[q][q]
        a[p][p] = app - t * apq
        a[q][q] = aqq + t * apq
        a[p][q] = a[q][p] = 0.0
        for k in range(n):
            if k != p and k != q:
                akp, akq = a[k][p], a[k][q]
                a[k][p] = a[p][k] = c * akp - s * akq
                a[k][q] = a[q][k] = s * akp + c * akq
    return [a[i][i] for i in range(n)]


def _rank_and_condition(design):
    rows, columns = len(design), len(design[0])
    norms = [math.sqrt(sum(row[j] * row[j] for row in design)) for j in range(columns)]
    # Keep zero-information columns in the Gram matrix as zero columns so the
    # reported rank reflects the actual number of independent parameters.
    safe_norms = [norm if norm > 1e-14 else 1.0 for norm in norms]
    normalized = [[row[j] / safe_norms[j] for j in range(columns)] for row in design]
    gram = [[sum(row[i] * row[j] for row in normalized) for j in range(columns)]
            for i in range(columns)]
    eigen = _jacobi_eigenvalues(gram)
    max_eigen = max(eigen, default=0.0)
    threshold = max_eigen * 1e-10
    positive = [value for value in eigen if value > threshold]
    rank = len(positive)
    condition = math.sqrt(max_eigen / min(positive)) if max_eigen > 0 and rank == columns else math.inf
    return rank, condition, norms


def _nnls_coordinate_descent(design, target, norms, tolerance=1e-11, max_iterations=20000):
    rows, columns = len(design), len(design[0])
    a = [[row[j] / norms[j] for j in range(columns)] for row in design]
    x = [0.0] * columns
    residual = target[:]
    converged = False
    for iteration in range(1, max_iterations + 1):
        largest_delta = 0.0
        for j in range(columns):
            gradient = sum(a[i][j] * residual[i] for i in range(rows))
            new_value = max(0.0, x[j] + gradient)
            delta = new_value - x[j]
            if delta:
                for i in range(rows):
                    residual[i] -= delta * a[i][j]
                x[j] = new_value
                largest_delta = max(largest_delta, abs(delta))
        if largest_delta <= tolerance * max(1.0, max(x, default=0.0)):
            converged = True
            break
    physical = [x[j] / norms[j] for j in range(columns)]
    return physical, residual, iteration, converged


def identify_lptn_conductances(case: dict) -> dict:
    if not isinstance(case, dict):
        raise ValueError("input must be one JSON object")
    evidence = case.get("evidence_type")
    if evidence not in {"synthetic_calculation", "manufacturer_documentation", "measured", "estimated", "identified"}:
        raise ValueError("evidence_type must identify the measurement dataset evidence class")
    nodes = case.get("nodes")
    edges = case.get("edges")
    measurements = case.get("measurements")
    intervals = case.get("interval_losses")
    if not isinstance(nodes, list) or not nodes or not isinstance(edges, list) or not edges:
        raise ValueError("nodes and edges must be non-empty arrays")
    if not isinstance(measurements, list) or len(measurements) < 2:
        raise ValueError("at least two synchronized temperature measurements are required")
    if not isinstance(intervals, list) or len(intervals) != len(measurements) - 1:
        raise ValueError("interval_losses count must equal measurements count minus one")

    node_ids, capacities = [], []
    for node in nodes:
        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id or node_id == "ambient" or node_id in node_ids:
            raise ValueError("node ids must be unique non-empty strings")
        node_ids.append(node_id)
        capacities.append(_number(node.get("heat_capacity_j_per_k"), f"{node_id}.heat_capacity_j_per_k", positive=True))

    edge_ids, edge_pairs = set(), set()
    normalized_edges = []
    for edge in edges:
        edge_id, a, b = edge.get("id"), edge.get("node_a"), edge.get("node_b")
        if not isinstance(edge_id, str) or not edge_id or edge_id in edge_ids:
            raise ValueError("edge ids must be unique non-empty strings")
        if a not in node_ids or (b not in node_ids and b != "ambient") or a == b:
            raise ValueError(f"edge {edge_id} has an invalid endpoint")
        pair = tuple(sorted((a, b)))
        if pair in edge_pairs:
            raise ValueError(f"duplicate edge {pair}")
        edge_ids.add(edge_id)
        edge_pairs.add(pair)
        normalized_edges.append({"id": edge_id, "node_a": a, "node_b": b})

    times, temps, ambients = [], [], []
    for sample_index, sample in enumerate(measurements):
        time = _number(sample.get("time_s"), f"measurements[{sample_index}].time_s")
        if times and time <= times[-1]:
            raise ValueError("measurement time_s values must be strictly increasing")
        times.append(time)
        ambient = _number(sample.get("ambient_temperature_c"), f"measurements[{sample_index}].ambient_temperature_c")
        ambients.append(ambient)
        temperature_map = sample.get("temperatures_c")
        if not isinstance(temperature_map, dict) or any(node_id not in temperature_map for node_id in node_ids):
            raise ValueError(f"measurements[{sample_index}] must contain all node temperatures")
        temps.append([_number(temperature_map[node_id], f"measurements[{sample_index}].{node_id}") for node_id in node_ids])

    design, target = [], []
    for k, interval in enumerate(intervals):
        dt = times[k + 1] - times[k]
        powers = interval.get("losses_w")
        if not isinstance(powers, dict):
            raise ValueError(f"interval_losses[{k}].losses_w must be an object")
        next_temp = temps[k + 1]
        for node_index, node_id in enumerate(node_ids):
            power = _number(powers.get(node_id, 0.0), f"interval_losses[{k}].{node_id}")
            if power < 0.0:
                raise ValueError(f"interval_losses[{k}].{node_id} loss power must be >= 0")
            row = []
            for edge in normalized_edges:
                a, b = edge["node_a"], edge["node_b"]
                if node_id == a:
                    ia = node_ids.index(a)
                    coefficient = ambients[k + 1] - next_temp[ia] if b == "ambient" else next_temp[node_ids.index(b)] - next_temp[ia]
                elif b != "ambient" and node_id == b:
                    ib = node_ids.index(b)
                    coefficient = next_temp[node_ids.index(a)] - next_temp[ib]
                else:
                    coefficient = 0.0
                row.append(coefficient)
            design.append(row)
            target.append(capacities[node_index] * (next_temp[node_index] - temps[k][node_index]) / dt - power)

    rank, condition, norms = _rank_and_condition(design)
    parameter_count = len(normalized_edges)
    if rank < parameter_count:
        raise ValueError(f"thermal conductance parameters are not identifiable: design rank {rank} < {parameter_count}; improve independent thermal excitation or reduce parameters")
    max_condition = _number(case.get("max_condition_number", 1e8), "max_condition_number", positive=True)
    if condition > max_condition:
        raise ValueError(f"thermal conductance design is ill-conditioned: condition estimate {condition:.6g} > {max_condition:.6g}")
    estimates, residual, iterations, converged = _nnls_coordinate_descent(design, target, norms)
    if not converged:
        raise ValueError("non-negative least-squares solver did not converge")

    residual_rmse = math.sqrt(sum(value * value for value in residual) / len(residual))
    estimated_edges = []
    for edge, conductance in zip(normalized_edges, estimates):
        resistance = 1.0 / conductance if conductance > 1e-14 else None
        estimated_edges.append({
            **edge, "thermal_conductance_w_per_k": conductance,
            "thermal_resistance_k_per_w": resistance
        })
    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "method": "NON_NEGATIVE_LEAST_SQUARES_ON_BACKWARD_EULER_HEAT_BALANCE",
        "evidence_type": evidence,
        "estimated_parameter_count": parameter_count,
        "design_rank": rank,
        "design_condition_number_estimate": condition,
        "identifiability_status": "full_column_rank_and_conditioned",
        "solver": "cyclic_coordinate_descent_nnls",
        "solver_iterations": iterations,
        "residual_heat_balance_rmse_w": residual_rmse,
        "fixed_heat_capacities_j_per_k": {node_id: cap for node_id, cap in zip(node_ids, capacities)},
        "estimated_edges": estimated_edges,
        "verdict": "PARAMETER_FIT_ONLY_NOT_A_THERMAL_MODEL_VALIDATION_OR_PRODUCT_RATING",
        "limitations": [
            "Only edge conductances are estimated; node heat capacities are fixed inputs and must have independent evidence.",
            "The backward-Euler heat-balance regression assumes synchronized node temperatures, ambient temperature and interval-average assigned losses.",
            "Finite-difference temperature derivatives amplify measurement noise; filtering, sensor calibration, latency alignment and uncertainty analysis are required for measured data.",
            "Full column rank and a finite condition estimate are necessary numerical checks, not proof that the chosen topology is physically correct.",
            "A fitted resistance can absorb omitted heat paths and loss allocation errors; validate on independent operating profiles and cooling conditions.",
            "No confidence interval, sensor bias, topology discovery, loss separation, model residual whiteness or product-specific temperature limit is inferred.",
            "Synthetic input verifies software mathematics only; no motor rig, HIL, thermal test or field validation is implied."
        ]
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = identify_lptn_conductances(case)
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
