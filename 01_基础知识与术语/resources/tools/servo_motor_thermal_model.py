#!/usr/bin/env python3
"""Single-node winding-equivalent thermal model; not a motor qualification tool."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def _finite_number(obj: dict, key: str, *, minimum: float | None = None,
                   exclusive_minimum: bool = False) -> float:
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


def _advance_temperature(temp_c: float, duration_s: float, copper_loss_ref_w: float,
                         other_loss_w: float, *, ambient_c: float,
                         reference_c: float, copper_alpha_per_c: float,
                         thermal_resistance_k_per_w: float,
                         thermal_capacitance_j_per_k: float) -> float:
    """Exact solution for constant segment losses and linear copper R(T)."""
    rth = thermal_resistance_k_per_w
    cth = thermal_capacitance_j_per_k
    # x = T - Tamb; Pcu(T) = Pcu_ref * (1 + alpha * (T - Tref)).
    feedback = copper_loss_ref_w * copper_alpha_per_c
    decay_w_per_k = 1.0 / rth - feedback
    if decay_w_per_k <= 0.0:
        raise ValueError("temperature-dependent copper-loss feedback makes this one-node model non-stable")
    source_w = (copper_loss_ref_w *
                (1.0 + copper_alpha_per_c * (ambient_c - reference_c)) +
                other_loss_w)
    equilibrium_rise = source_w / decay_w_per_k
    tau_s = cth / decay_w_per_k
    decay = math.exp(-duration_s / tau_s)
    return ambient_c + equilibrium_rise + (temp_c - ambient_c - equilibrium_rise) * decay


def calculate_thermal_case(case: dict) -> dict:
    """Run repeated periodic loss segments until periodic steady state or cycle limit.

    copper_loss_ref_w is winding copper loss at reference_temperature_c. It is
    adjusted linearly using copper_temperature_coefficient_per_c. other_loss_w
    is an explicitly lumped, constant loss assigned to the same thermal node.
    Rth and Cth are effective winding-node-to-ambient parameters and must be
    identified for the actual motor, mounting and cooling configuration.
    """
    if not isinstance(case, dict):
        raise ValueError("input must be one JSON object")
    if case.get("evidence_type") not in {
        "synthetic_calculation", "manufacturer_documentation",
        "measured", "estimated", "identified"
    }:
        raise ValueError("evidence_type must identify the parameter evidence class")

    ambient = _finite_number(case, "ambient_temperature_c")
    initial = _finite_number(case, "initial_winding_temperature_c")
    reference = _finite_number(case, "reference_temperature_c")
    alpha = _finite_number(case, "copper_temperature_coefficient_per_c", minimum=0.0)
    rth = _finite_number(case, "thermal_resistance_winding_to_ambient_k_per_w",
                         minimum=0.0, exclusive_minimum=True)
    cth = _finite_number(case, "thermal_capacitance_winding_equivalent_j_per_k",
                         minimum=0.0, exclusive_minimum=True)
    max_cycles = case.get("max_cycle_count", 10000)
    if isinstance(max_cycles, bool) or not isinstance(max_cycles, int) or max_cycles < 1:
        raise ValueError("max_cycle_count must be a positive integer")
    tolerance = _finite_number(case, "periodic_convergence_tolerance_c", minimum=0.0,
                               ) if "periodic_convergence_tolerance_c" in case else 1e-6
    if tolerance <= 0.0:
        raise ValueError("periodic_convergence_tolerance_c must be > 0")

    segments = case.get("loss_segments")
    if not isinstance(segments, list) or not segments:
        raise ValueError("loss_segments must be a non-empty array")
    normalized = []
    cycle_time = 0.0
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict):
            raise ValueError(f"loss_segments[{index}] must be an object")
        duration = _finite_number(segment, "duration_s", minimum=0.0, exclusive_minimum=True)
        copper = _finite_number(segment, "copper_loss_ref_w", minimum=0.0)
        other = _finite_number(segment, "other_loss_w", minimum=0.0)
        normalized.append({
            "segment": str(segment.get("segment", f"segment_{index}")),
            "duration_s": duration,
            "copper_loss_ref_w": copper,
            "other_loss_w": other,
        })
        cycle_time += duration

    temp = initial
    converged = False
    final_trace = []
    cycles_simulated = 0
    start_of_last_cycle = temp
    for cycle in range(1, max_cycles + 1):
        start_temp = temp
        trace = []
        elapsed = 0.0
        peak = temp
        for segment in normalized:
            end_temp = _advance_temperature(
                temp, segment["duration_s"], segment["copper_loss_ref_w"],
                segment["other_loss_w"], ambient_c=ambient, reference_c=reference,
                copper_alpha_per_c=alpha, thermal_resistance_k_per_w=rth,
                thermal_capacitance_j_per_k=cth,
            )
            trace.append({
                **segment,
                "time_start_s": elapsed,
                "time_end_s": elapsed + segment["duration_s"],
                "winding_temperature_start_c": temp,
                "winding_temperature_end_c": end_temp,
            })
            elapsed += segment["duration_s"]
            temp = end_temp
            peak = max(peak, temp)
        cycles_simulated = cycle
        start_of_last_cycle = start_temp
        final_trace = trace
        if abs(temp - start_temp) <= tolerance:
            converged = True
            break

    copper_energy = sum(s["copper_loss_ref_w"] * s["duration_s"] for s in normalized)
    other_energy = sum(s["other_loss_w"] * s["duration_s"] for s in normalized)
    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "model": "SINGLE_NODE_WINDING_EQUIVALENT_LPTN",
        "evidence_type": case["evidence_type"],
        "cycle_time_s": cycle_time,
        "cycles_simulated": cycles_simulated,
        "periodic_steady_state_reached": converged,
        "periodic_convergence_tolerance_c": tolerance,
        "cycle_start_temperature_c": start_of_last_cycle,
        "cycle_end_temperature_c": temp,
        "peak_winding_temperature_in_final_cycle_c": max(
            [start_of_last_cycle] + [s["winding_temperature_end_c"] for s in final_trace]
        ),
        "ambient_temperature_c": ambient,
        "thermal_resistance_winding_to_ambient_k_per_w": rth,
        "thermal_capacitance_winding_equivalent_j_per_k": cth,
        "nominal_cycle_copper_energy_at_reference_temperature_j": copper_energy,
        "nominal_cycle_other_loss_energy_j": other_energy,
        "nominal_cycle_copper_loss_average_w": copper_energy / cycle_time,
        "nominal_cycle_other_loss_average_w": other_energy / cycle_time,
        "temperature_trace_final_cycle": final_trace,
        "verdict": "NOT_A_MOTOR_RATING_OR_CONTINUOUS_DUTY_VERDICT",
        "limitations": [
            "One effective winding-to-ambient thermal node only; no separate stator, rotor, magnet, bearing, housing or drive nodes.",
            "Copper loss is an input at reference_temperature_c; linear copper resistance feedback is an approximation.",
            "other_loss_w is an explicit lumped input; iron, magnet, mechanical and inverter losses are not inferred or separated.",
            "Rth and Cth must be measured or identified for the exact motor, mounting, orientation, airflow/cooling and operating range.",
            "No winding insulation class limit, magnet limit, bearing limit, sensor location offset, drive derating or manufacturer duty rating is inferred.",
            "A periodic thermal state is only a model result; no product qualification, safety approval or measured temperature validation is implied."
        ]
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = calculate_thermal_case(case)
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
