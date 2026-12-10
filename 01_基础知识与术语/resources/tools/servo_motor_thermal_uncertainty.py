#!/usr/bin/env python3
"""Monte Carlo propagation of independent thermal-model input distributions."""
from __future__ import annotations

import argparse
import copy
import json
import math
import random
from pathlib import Path
from statistics import mean, stdev

try:
    from servo_motor_lptn import calculate_lptn_case
    from servo_motor_thermal_model import calculate_thermal_case
except ImportError:
    from .servo_motor_lptn import calculate_lptn_case
    from .servo_motor_thermal_model import calculate_thermal_case


def _number(value, name, minimum=None, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"{name} must be a finite JSON number")
    value = float(value)
    if positive and value <= 0:
        raise ValueError(f"{name} must be > 0")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return value


def _quantile(values, probability):
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower, upper = int(math.floor(position)), int(math.ceil(position))
    return ordered[lower] if lower == upper else ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _distribution_bounds(distribution):
    kind = distribution.get("type")
    if kind == "normal":
        mean_value = _number(distribution.get("mean"), "distribution.mean")
        sd = _number(distribution.get("standard_deviation"), "distribution.standard_deviation", 0.0)
        return mean_value - 6.0 * sd, mean_value + 6.0 * sd
    if kind == "rectangular":
        lower = _number(distribution.get("lower"), "distribution.lower")
        upper = _number(distribution.get("upper"), "distribution.upper")
        if upper < lower:
            raise ValueError("rectangular distribution upper must be >= lower")
        return lower, upper
    if kind == "triangular":
        lower = _number(distribution.get("lower"), "distribution.lower")
        mode = _number(distribution.get("mode"), "distribution.mode")
        upper = _number(distribution.get("upper"), "distribution.upper")
        if not lower <= mode <= upper or upper < lower:
            raise ValueError("triangular distribution requires lower <= mode <= upper")
        return lower, upper
    if kind == "lognormal":
        median = _number(distribution.get("median"), "distribution.median", positive=True)
        log_sd = _number(distribution.get("log_standard_deviation"), "distribution.log_standard_deviation", 0.0)
        return median * math.exp(-6.0 * log_sd), median * math.exp(6.0 * log_sd)
    raise ValueError("distribution.type must be normal, rectangular, triangular or lognormal")


def _draw(distribution, rng):
    kind = distribution["type"]
    if kind == "normal":
        return rng.gauss(float(distribution["mean"]), float(distribution["standard_deviation"]))
    if kind == "rectangular":
        return rng.uniform(float(distribution["lower"]), float(distribution["upper"]))
    if kind == "triangular":
        return rng.triangular(float(distribution["lower"]), float(distribution["upper"]), float(distribution["mode"]))
    median = float(distribution["median"])
    return rng.lognormvariate(math.log(median), float(distribution["log_standard_deviation"]))


def _allowed_target(model_type, target):
    kind, field = target.get("kind"), target.get("field")
    if model_type == "single_node_winding":
        if kind == "case_parameter":
            return field in {
                "ambient_temperature_c", "initial_winding_temperature_c", "reference_temperature_c",
                "copper_temperature_coefficient_per_c", "thermal_resistance_winding_to_ambient_k_per_w",
                "thermal_capacitance_winding_equivalent_j_per_k"
            }
        if kind == "loss_segment":
            return field in {"copper_loss_ref_w", "other_loss_w"}
    if model_type == "multi_node_lptn":
        if kind == "case_parameter":
            return field == "ambient_temperature_c"
        if kind == "node_parameter":
            return field in {"heat_capacity_j_per_k", "initial_temperature_c"}
        if kind == "edge_parameter":
            return field == "thermal_resistance_k_per_w"
        if kind == "loss_component_power":
            return field == "power_w"
    return False


def _find_one(items, predicate, name):
    found = [item for item in items if predicate(item)]
    if len(found) != 1:
        raise ValueError(f"target {name} must resolve to exactly one model input")
    return found[0]


def _apply_target(case, model_type, target, value):
    kind, field = target["kind"], target["field"]
    if not _allowed_target(model_type, target):
        raise ValueError(f"target field {field} is not supported for {model_type}/{kind}")
    if kind == "case_parameter":
        case[field] = value
    elif kind == "node_parameter":
        node = _find_one(case.get("nodes", []), lambda x: x.get("id") == target.get("node_id"), target.get("node_id"))
        node[field] = value
    elif kind == "edge_parameter":
        edge = _find_one(case.get("edges", []), lambda x: x.get("id") == target.get("edge_id"), target.get("edge_id"))
        edge[field] = value
    elif kind == "loss_component_power":
        segment = _find_one(case.get("loss_segments", []), lambda x: x.get("segment") == target.get("segment"), target.get("segment"))
        component = _find_one(segment.get("loss_components", []), lambda x: x.get("component") == target.get("component"), target.get("component"))
        component[field] = value
    else:
        segment = _find_one(case.get("loss_segments", []), lambda x: x.get("segment") == target.get("segment"), target.get("segment"))
        segment[field] = value


def _validate_target_distribution(model_type, item):
    target, distribution = item.get("target"), item.get("distribution")
    if not isinstance(target, dict) or not isinstance(distribution, dict):
        raise ValueError("each uncertainty input requires target and distribution objects")
    if not _allowed_target(model_type, target):
        raise ValueError(f"unsupported uncertainty target: {target}")
    low, _ = _distribution_bounds(distribution)
    field = target.get("field")
    nonnegative = field in {
        "copper_temperature_coefficient_per_c", "copper_loss_ref_w", "other_loss_w", "power_w"
    }
    positive = field in {
        "thermal_resistance_winding_to_ambient_k_per_w", "thermal_capacitance_winding_equivalent_j_per_k",
        "heat_capacity_j_per_k", "thermal_resistance_k_per_w"
    }
    if (positive or nonnegative) and distribution.get("type") == "normal":
        raise ValueError(f"normal distribution has unbounded support for constrained parameter {field}; use lognormal or a positive bounded distribution")
    if positive and low <= 0:
        raise ValueError(f"distribution for positive parameter {field} must have a strictly positive lower bound")
    if nonnegative and low < 0:
        raise ValueError(f"distribution for non-negative parameter {field} must not include negative values")


def _extract_outputs(model_type, result):
    values = {}
    if model_type == "single_node_winding":
        node_id = "winding"
        values[f"cycle_start_temperature_c/{node_id}"] = result["cycle_start_temperature_c"]
        values[f"cycle_end_temperature_c/{node_id}"] = result["cycle_end_temperature_c"]
        values[f"peak_temperature_c/{node_id}"] = result["peak_winding_temperature_in_final_cycle_c"]
        for item in result["temperature_trace_final_cycle"]:
            values[f"segment_end_temperature_c/{item['segment']}/{node_id}"] = item["winding_temperature_end_c"]
    else:
        for node_id, value in result["cycle_start_temperature_c"].items():
            values[f"cycle_start_temperature_c/{node_id}"] = value
        for node_id, value in result["cycle_end_temperature_c"].items():
            values[f"cycle_end_temperature_c/{node_id}"] = value
        for node_id, value in result["peak_temperature_final_cycle_c"].items():
            values[f"peak_temperature_c/{node_id}"] = value
        for item in result["temperature_trace_final_cycle"]:
            for node_id, value in item["temperature_end_c"].items():
                values[f"segment_end_temperature_c/{item['segment']}/{node_id}"] = value
    return values


def propagate_thermal_uncertainty(case: dict) -> dict:
    if not isinstance(case, dict):
        raise ValueError("input must be one JSON object")
    if case.get("evidence_type") not in {"synthetic_calculation", "measured", "estimated", "identified", "manufacturer_documentation"}:
        raise ValueError("evidence_type must identify the uncertainty propagation evidence class")
    model_type = case.get("model_type")
    if model_type not in {"single_node_winding", "multi_node_lptn"}:
        raise ValueError("model_type must be single_node_winding or multi_node_lptn")
    nominal_case = case.get("nominal_case")
    if not isinstance(nominal_case, dict):
        raise ValueError("nominal_case must be a thermal-model input object")
    if case.get("dependence_model") != "independent_marginals":
        raise ValueError("dependence_model must explicitly be independent_marginals; correlated inputs are not assumed")
    inputs = case.get("uncertainty_inputs")
    if not isinstance(inputs, list) or not inputs:
        raise ValueError("uncertainty_inputs must be a non-empty array")
    ids = []
    for item in inputs:
        if not isinstance(item, dict):
            raise ValueError("each uncertainty input must be an object")
        input_id = item.get("id")
        if not isinstance(input_id, str) or not input_id or input_id in ids:
            raise ValueError("uncertainty input ids must be unique non-empty strings")
        ids.append(input_id)
        _validate_target_distribution(model_type, item)

    draws = case.get("draw_count", 500)
    if isinstance(draws, bool) or not isinstance(draws, int) or draws < 50 or draws > 10000:
        raise ValueError("draw_count must be an integer from 50 through 10000")
    seed = case.get("random_seed", 20261210)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("random_seed must be an integer")
    rng = random.Random(seed)

    solver = calculate_thermal_case if model_type == "single_node_winding" else calculate_lptn_case
    nominal_result = solver(copy.deepcopy(nominal_case))
    nominal_outputs = _extract_outputs(model_type, nominal_result)
    output_samples = {key: [] for key in nominal_outputs}
    input_samples = {item["id"]: [] for item in inputs}
    converged = 0

    for draw_index in range(draws):
        sample_case = copy.deepcopy(nominal_case)
        for item in inputs:
            value = _draw(item["distribution"], rng)
            _apply_target(sample_case, model_type, item["target"], value)
            input_samples[item["id"]].append(value)
        try:
            result = solver(sample_case)
        except ValueError as exc:
            raise ValueError(f"Monte Carlo draw {draw_index} produced an invalid model input: {exc}") from exc
        if result.get("periodic_steady_state_reached"):
            converged += 1
        outputs = _extract_outputs(model_type, result)
        if set(outputs) != set(output_samples):
            raise ValueError("thermal model output keys changed across Monte Carlo draws")
        for key, value in outputs.items():
            output_samples[key].append(_number(value, f"draw[{draw_index}].{key}"))

    summaries = {}
    for key, values in output_samples.items():
        summaries[key] = {
            "nominal_value": nominal_outputs[key],
            "mean": mean(values),
            "standard_deviation": stdev(values) if len(values) > 1 else 0.0,
            "minimum": min(values),
            "quantile_2_5_percent": _quantile(values, 0.025),
            "median": _quantile(values, 0.5),
            "quantile_97_5_percent": _quantile(values, 0.975),
            "maximum": max(values),
        }

    correlation_sensitivity = {}
    primary_outputs = [key for key in summaries if key.startswith("cycle_end_temperature_c/") or key.startswith("peak_temperature_c/")]
    for input_id, x_values in input_samples.items():
        x_mean = mean(x_values)
        x_var = sum((x - x_mean) ** 2 for x in x_values)
        per_output = {}
        for output_key in primary_outputs:
            y_values = output_samples[output_key]
            y_mean = mean(y_values)
            y_var = sum((y - y_mean) ** 2 for y in y_values)
            covariance = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, y_values))
            per_output[output_key] = covariance / math.sqrt(x_var * y_var) if x_var > 0 and y_var > 0 else None
        correlation_sensitivity[input_id] = per_output

    result = {
        "case_id": case.get("case_id", "UNNAMED"),
        "model_type": model_type,
        "evidence_type": case["evidence_type"],
        "propagation_method": "MONTE_CARLO_THROUGH_EXISTING_SERVO_THERMAL_MODEL",
        "dependence_model": "independent_marginals",
        "random_seed": seed,
        "requested_draw_count": draws,
        "accepted_draw_count": draws,
        "periodic_steady_state_fraction": converged / draws,
        "input_uncertainty_count": len(inputs),
        "output_summaries": summaries,
        "input_output_pearson_sensitivity": correlation_sensitivity,
        "verdict": "INPUT_UNCERTAINTY_PROPAGATION_ONLY_NOT_EXPERIMENTAL_VALIDATION_OR_PRODUCT_RATING",
        "limitations": [
            "Input distributions are sampled independently; correlations and common-cause dependencies are not represented.",
            "The supplied distributions, bounds and standard deviations are user evidence inputs, not inferred from sparse data.",
            "The Monte Carlo spread covers only listed uncertain inputs; model-form error, unmodeled heat paths, solver error and unlisted parameters are excluded.",
            "Measurement-system uncertainty is not injected into model parameters; keep sensor uncertainty in the 56.212 measurement budget and combine it during validation.",
            "The underlying thermal model retains its own assumptions, including fixed topology and heat capacities/resistances or single-node copper-loss approximation.",
            "The 2.5/97.5 percentiles are empirical simulation quantiles, not automatically a confidence or coverage guarantee.",
            "The Pearson sensitivity coefficients are descriptive and may miss nonlinear or non-monotonic effects.",
            "Synthetic Monte Carlo output does not imply a real motor test, HIL, product qualification or safety approval."
        ]
    }
    if case.get("include_samples", False):
        result["sampled_values_by_quantity"] = output_samples
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = propagate_thermal_uncertainty(case)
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
