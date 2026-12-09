#!/usr/bin/env python3
"""Partial, assumption-explicit servo/load calculation kernel (not a product selector)."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

G_M_S2 = 9.80665


def _number(case: dict, key: str, *, minimum: float | None = None,
            exclusive_minimum: bool = False) -> float:
    if key not in case:
        raise ValueError(f"missing required input: {key}")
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
    """Calculate an inertia-only rest-to-rest trapezoidal profile.

    load_inertia_motor_side_kg_m2 MUST already be reflected to the motor shaft.
    The signed profile assumes positive-direction motion: acceleration torque is
    positive and deceleration torque is negative. Load torque, friction, gravity,
    thermal behavior, brake sizing, and regen resistor sizing are not inferred.
    """
    if not isinstance(case, dict):
        raise ValueError("input must be one JSON object")

    j_load = _number(case, "load_inertia_motor_side_kg_m2", minimum=0.0)
    j_motor = _number(case, "motor_rotor_inertia_kg_m2", minimum=0.0, exclusive_minimum=True)
    ratio = _number(case, "gear_ratio_motor_to_load", minimum=0.0, exclusive_minimum=True)
    efficiency = _number(case, "transmission_efficiency", minimum=0.0, exclusive_minimum=True)
    if efficiency > 1.0:
        raise ValueError("transmission_efficiency must be <= 1")

    t_acc = _number(case, "acceleration_time_s", minimum=0.0, exclusive_minimum=True)
    t_const = _number(case, "constant_speed_time_s", minimum=0.0)
    t_dec = _number(case, "deceleration_time_s", minimum=0.0, exclusive_minimum=True)
    t_dwell = _number(case, "dwell_time_s", minimum=0.0)
    t_cycle = _number(case, "cycle_time_s", minimum=0.0, exclusive_minimum=True)
    speed_rpm = _number(case, "max_speed_rpm", minimum=0.0)
    motion_time = t_acc + t_const + t_dec + t_dwell
    if motion_time > t_cycle + 1e-9:
        raise ValueError("motion segment durations exceed cycle_time_s")

    vertical = case.get("vertical_axis")
    if not isinstance(vertical, bool):
        raise ValueError("vertical_axis must be a JSON boolean")

    j_total = j_load + j_motor
    omega = speed_rpm * (2.0 * math.pi / 60.0)
    alpha_acc = omega / t_acc
    alpha_dec_abs = omega / t_dec
    torque_acc = j_total * alpha_acc
    torque_dec_abs = j_total * alpha_dec_abs
    peak_inertial = max(torque_acc, torque_dec_abs)
    gravity_torque = None

    if vertical:
        mechanism = case.get("mechanism_type")
        if mechanism != "vertical_ball_screw":
            raise ValueError("vertical_axis requires mechanism_type=vertical_ball_screw")
        mass = _number(case, "load_mass_kg", minimum=0.0, exclusive_minimum=True)
        lead = _number(case, "screw_lead_m", minimum=0.0, exclusive_minimum=True)
        # Magnitude for lifting only; direction and lowering efficiency are not inferred.
        gravity_torque = mass * G_M_S2 * lead / (2.0 * math.pi * efficiency * ratio)

    # Signed inertial profile for a positive-direction, rest-to-rest trapezoid.
    profile = []
    cursor = 0.0

    def add_segment(name: str, duration: float, torque: float,
                    speed_start: float, speed_end: float) -> None:
        nonlocal cursor
        if duration <= 0.0:
            return
        profile.append({
            "segment": name,
            "time_start_s": cursor,
            "time_end_s": cursor + duration,
            "duration_s": duration,
            "inertial_torque_nm": torque,
            "speed_start_rad_s": speed_start,
            "speed_end_rad_s": speed_end,
        })
        cursor += duration

    add_segment("acceleration", t_acc, torque_acc, 0.0, omega)
    add_segment("constant_speed", t_const, 0.0, omega, omega)
    add_segment("deceleration", t_dec, -torque_dec_abs, omega, 0.0)
    add_segment("dwell", t_dwell, 0.0, 0.0, 0.0)
    idle = max(0.0, t_cycle - cursor)
    add_segment("unallocated_cycle_remainder", idle, 0.0, 0.0, 0.0)

    # Inertial-only RMS over the complete cycle. This is not motor thermal RMS.
    rms_inertial = math.sqrt(
        (torque_acc * torque_acc * t_acc + torque_dec_abs * torque_dec_abs * t_dec)
        / t_cycle
    )
    kinetic_energy = 0.5 * j_total * omega * omega

    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "calculation_scope": "INERTIA_ONLY_SIGNED_TRAPEZOIDAL_PROFILE",
        "load_inertia_motor_side_kg_m2": j_load,
        "motor_rotor_inertia_kg_m2": j_motor,
        "total_rotational_inertia_motor_side_kg_m2": j_total,
        "load_to_motor_inertia_ratio": j_load / j_motor,
        "motor_speed_rad_s": omega,
        "acceleration_rad_s2": alpha_acc,
        "deceleration_magnitude_rad_s2": alpha_dec_abs,
        "acceleration_inertial_torque_nm": torque_acc,
        "deceleration_inertial_torque_magnitude_nm": torque_dec_abs,
        "peak_inertial_torque_magnitude_nm": peak_inertial,
        "inertial_cycle_rms_torque_nm": rms_inertial,
        "inertial_torque_profile": profile,
        "vertical_lifting_gravity_torque_magnitude_nm": gravity_torque,
        "non_directional_torque_envelope_nm": peak_inertial + (gravity_torque or 0.0),
        "rotational_kinetic_energy_at_max_speed_j": kinetic_energy,
        "verdict": "NOT_A_SELECTION_OR_SAFETY_VERDICT",
        "limitations": [
            "Load inertia input is assumed already reflected to the motor shaft; no second gear-ratio reflection is applied.",
            "The signed profile assumes positive-direction rest-to-rest motion; reverse-direction signs must be inverted.",
            "External process torque, friction, screw/gear losses beyond the supplied efficiency, and direction-dependent torque signs are not modeled.",
            "Vertical gravity torque remains a lifting-magnitude estimate and is not combined into the signed profile; lowering, backdriving, counterbalance, and brake holding are not evaluated.",
            "inertial_cycle_rms_torque_nm includes only modeled inertial acceleration/deceleration torque; it is not thermal-equivalent motor torque and excludes holding/load torque.",
            "The scalar torque envelope is not a time-aligned total-load torque peak.",
            "No torque-speed curve, peak-overload duration curve, motor temperature, drive current, DC-bus, or regenerative resistor sizing is evaluated.",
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
