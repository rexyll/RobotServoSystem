#!/usr/bin/env python3
"""Assumption-explicit servo/load calculator; results are not a product-selection verdict."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

G_M_S2 = 9.80665


def _number(case: dict, key: str, *, default=None, minimum: float | None = None,
            exclusive_minimum: bool = False) -> float:
    if key not in case:
        if default is None:
            raise ValueError(f"missing required input: {key}")
        value = default
    else:
        value = case[key]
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


def calculate_case(case: dict) -> dict:
    """Calculate an inertia profile and, when explicitly supplied, signed load torque.

    load_inertia_motor_side_kg_m2 is already reflected to the motor shaft.
    external_load_torque_load_side_nm is a SIGNED actuator torque demand at the
    load shaft (positive in the chosen positive coordinate). Friction is a
    non-negative resisting magnitude at the load shaft. For vertical axes the
    positive coordinate is defined as upward and gravity is added in + direction.

    Directional efficiencies are empirical/mechanical efficiencies for positive
    and negative travel directions, not inferred from a gearbox datasheet.
    The load-torque mapping uses motoring: Tm=Tload/(i*eta), regeneration:
    Tm=Tload*eta/i. Static dwell uses the conservative motoring mapping and is
    flagged as an approximation. No thermal or safety verdict is produced.
    """
    if not isinstance(case, dict):
        raise ValueError("input must be one JSON object")

    j_load = _number(case, "load_inertia_motor_side_kg_m2", minimum=0.0)
    j_motor = _number(case, "motor_rotor_inertia_kg_m2", minimum=0.0, exclusive_minimum=True)
    ratio = _number(case, "gear_ratio_motor_to_load", minimum=0.0, exclusive_minimum=True)
    eta_legacy = _number(case, "transmission_efficiency", minimum=0.0, exclusive_minimum=True)
    if eta_legacy > 1.0:
        raise ValueError("transmission_efficiency must be <= 1")
    eta_pos = _number(case, "transmission_efficiency_positive_direction",
                      default=eta_legacy, minimum=0.0, exclusive_minimum=True)
    eta_neg = _number(case, "transmission_efficiency_negative_direction",
                      default=eta_legacy, minimum=0.0, exclusive_minimum=True)
    if eta_pos > 1.0 or eta_neg > 1.0:
        raise ValueError("directional transmission efficiencies must be <= 1")

    t_acc = _number(case, "acceleration_time_s", minimum=0.0, exclusive_minimum=True)
    t_const = _number(case, "constant_speed_time_s", minimum=0.0)
    t_dec = _number(case, "deceleration_time_s", minimum=0.0, exclusive_minimum=True)
    t_dwell = _number(case, "dwell_time_s", minimum=0.0)
    t_cycle = _number(case, "cycle_time_s", minimum=0.0, exclusive_minimum=True)
    speed_rpm = _number(case, "max_speed_rpm", minimum=0.0)
    motion_time = t_acc + t_const + t_dec + t_dwell
    if motion_time > t_cycle + 1e-9:
        raise ValueError("motion segment durations exceed cycle_time_s")

    direction = case.get("motion_direction", 1)
    if isinstance(direction, bool) or not isinstance(direction, int) or direction not in (-1, 1):
        raise ValueError("motion_direction must be integer +1 or -1")
    vertical = case.get("vertical_axis")
    if not isinstance(vertical, bool):
        raise ValueError("vertical_axis must be a JSON boolean")

    # Signed external load torque is permitted; friction magnitude must be >= 0.
    external_load = _number(case, "external_load_torque_load_side_nm", default=0.0)
    friction_load = _number(case, "friction_torque_load_side_nm", default=0.0, minimum=0.0)
    gravity_load = 0.0
    if vertical:
        if case.get("mechanism_type") != "vertical_ball_screw":
            raise ValueError("vertical_axis requires mechanism_type=vertical_ball_screw")
        mass = _number(case, "load_mass_kg", minimum=0.0, exclusive_minimum=True)
        lead = _number(case, "screw_lead_m", minimum=0.0, exclusive_minimum=True)
        gravity_load = direction * mass * G_M_S2 * lead / (2.0 * math.pi)

    j_total = j_load + j_motor
    omega_abs = speed_rpm * (2.0 * math.pi / 60.0)
    omega_signed = direction * omega_abs
    alpha_acc = direction * omega_abs / t_acc
    alpha_dec = -direction * omega_abs / t_dec
    torque_acc = j_total * alpha_acc
    torque_dec = j_total * alpha_dec
    kinetic_energy = 0.5 * j_total * omega_abs * omega_abs

    profile = []
    cursor = 0.0
    rms_integral = 0.0
    peak_total = 0.0

    def add_segment(name: str, duration: float, alpha: float, velocity: float,
                    static: bool = False) -> None:
        nonlocal cursor, rms_integral, peak_total
        if duration <= 0.0:
            return
        eta = eta_pos if direction > 0 else eta_neg
        # External torque is an actuator demand at the output shaft; gravity
        # is positive in the upward coordinate; friction opposes actual travel.
        friction_term = 0.0 if static else direction * friction_load
        load_torque = external_load + gravity_load + friction_term
        if static:
            flow = "static_hold_approximation"
            motor_load_torque = load_torque / (ratio * eta)
        elif load_torque * velocity >= 0.0:
            flow = "motoring"
            motor_load_torque = load_torque / (ratio * eta)
        else:
            flow = "regenerative"
            motor_load_torque = load_torque * eta / ratio
        inertial = j_total * alpha
        total = inertial + motor_load_torque
        rms_integral += total * total * duration
        peak_total = max(peak_total, abs(total))
        profile.append({
            "segment": name,
            "time_start_s": cursor,
            "time_end_s": cursor + duration,
            "duration_s": duration,
            "motion_direction": direction,
            "speed_rad_s": velocity,
            "acceleration_rad_s2": alpha,
            "inertial_torque_nm": inertial,
            "load_torque_load_side_nm": load_torque,
            "transmission_efficiency_used": eta,
            "power_flow": flow,
            "load_torque_motor_side_nm": motor_load_torque,
            "required_motor_torque_nm": total,
        })
        cursor += duration

    add_segment("acceleration", t_acc, alpha_acc, omega_signed / 2.0)
    add_segment("constant_speed", t_const, 0.0, omega_signed)
    add_segment("deceleration", t_dec, alpha_dec, omega_signed / 2.0)
    add_segment("dwell", t_dwell, 0.0, 0.0, static=True)
    idle = max(0.0, t_cycle - cursor)
    add_segment("unallocated_cycle_remainder", idle, 0.0, 0.0, static=True)

    rms_total = math.sqrt(rms_integral / t_cycle)
    gravity_motor_magnitude = abs(gravity_load) / (ratio * (eta_pos if direction > 0 else eta_neg))
    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "calculation_scope": "SIGNED_INERTIA_AND_LOAD_TORQUE_PROFILE",
        "load_inertia_motor_side_kg_m2": j_load,
        "motor_rotor_inertia_kg_m2": j_motor,
        "total_rotational_inertia_motor_side_kg_m2": j_total,
        "load_to_motor_inertia_ratio": j_load / j_motor,
        "motor_speed_rad_s": omega_signed,
        "acceleration_rad_s2": alpha_acc,
        "deceleration_rad_s2": alpha_dec,
        "acceleration_inertial_torque_nm": torque_acc,
        "deceleration_inertial_torque_nm": torque_dec,
        "deceleration_inertial_torque_magnitude_nm": abs(torque_dec),
        "peak_inertial_torque_magnitude_nm": max(abs(torque_acc), abs(torque_dec)),
        "inertial_cycle_rms_torque_nm": math.sqrt(
            (torque_acc * torque_acc * t_acc + torque_dec * torque_dec * t_dec) / t_cycle
        ),
        "required_motor_torque_profile": profile,
        "inertial_torque_profile": profile,
        "peak_required_motor_torque_magnitude_nm": peak_total,
        "cycle_rms_required_motor_torque_nm": rms_total,
        "vertical_gravity_load_torque_load_side_nm": gravity_load if vertical else None,
        "vertical_gravity_motor_torque_magnitude_nm": gravity_motor_magnitude if vertical else None,
        "vertical_lifting_gravity_torque_magnitude_nm": gravity_motor_magnitude if vertical and direction > 0 else None,
        "non_directional_torque_envelope_nm": max(abs(torque_acc), abs(torque_dec)) + (gravity_motor_magnitude if vertical else 0.0),
        "rotational_kinetic_energy_at_max_speed_j": kinetic_energy,
        "verdict": "NOT_A_SELECTION_OR_SAFETY_VERDICT",
        "limitations": [
            "Load inertia input must already be reflected to the motor shaft; no second ratio reflection is applied.",
            "External load torque is a signed actuator demand at the load shaft; sign convention and source must be documented by the caller.",
            "Positive vertical-axis coordinate is upward; downward travel reverses the friction sign but gravity remains negative in the load coordinate.",
            "Positive/negative travel efficiencies are caller-supplied directional values; they are not inferred from product identity or power-flow tests.",
            "Motoring/regeneration torque mapping is a simplified steady mechanical efficiency model; gearbox backlash, elastic effects, static friction, speed dependence and transient losses are omitted.",
            "Dwell and unallocated remainder use a conservative motoring efficiency mapping for static support; kinetic friction is omitted at zero speed because static friction is not identified by this input.",
            "Cycle RMS is calculated from this modeled torque profile only; it is not a validated motor thermal-equivalent torque.",
            "No torque-speed curve, peak-overload duration curve, drive current, DC bus, brake holding safety or regenerative resistor sizing is evaluated.",
            "Synthetic inputs and this calculation do not establish manufacturer compatibility, machine safety, or measured performance."
        ]
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path, help="one load-matching case JSON object")
    parser.add_argument("--output", type=Path, help="write result JSON to this path (default: stdout)")
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = calculate_case(case)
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
