"""Synthetic joint-encoder scale, zero and cyclic-error calibration model.

This module fits a bounded harmonic correction to externally referenced joint
angles. It never communicates with drives, encoders or robot controllers.
"""
from __future__ import annotations
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class EncoderSpec:
    counts_per_revolution: int
    gear_ratio: float = 1.0
    direction: int = 1
    location: str = "JOINT_OUTPUT"  # JOINT_OUTPUT or MOTOR_SHAFT
    harmonic_orders: tuple[int, ...] = (1, 2)

@dataclass(frozen=True)
class EncoderObservation:
    raw_count_unwrapped: int
    reference_joint_angle_rad: float
    sequence: int
    sample_window_id: str

@dataclass(frozen=True)
class EncoderCalibration:
    accepted: bool
    status: str
    reason: str
    nominal_joint_rad_per_count: float | None
    zero_offset_rad: float | None
    scale_error_fraction: float | None
    harmonic_coefficients_rad: tuple[tuple[int, float, float], ...]
    fitted_observation_count: int
    parameter_count: int
    rank: int
    normalized_pivot_ratio: float | None
    residual_rms_rad: float | None
    residual_max_abs_rad: float | None
    quantization_half_step_rad: float | None
    next_sequence: int | None

def _finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

def _bad(reason, count=0, params=0):
    return EncoderCalibration(False, "INDETERMINATE", reason, None, None, None,
                              (), count, params, 0, None, None, None, None, None)

def _validate_spec(spec):
    if not isinstance(spec, EncoderSpec):
        return "invalid_encoder_spec"
    if isinstance(spec.counts_per_revolution, bool) or not isinstance(spec.counts_per_revolution, int) or spec.counts_per_revolution < 2:
        return "invalid_counts_per_revolution"
    if not _finite(spec.gear_ratio) or spec.gear_ratio <= 0:
        return "invalid_gear_ratio"
    if isinstance(spec.direction, bool) or spec.direction not in (-1, 1):
        return "invalid_encoder_direction"
    if spec.location not in ("JOINT_OUTPUT", "MOTOR_SHAFT"):
        return "invalid_encoder_location"
    if spec.location == "JOINT_OUTPUT" and abs(spec.gear_ratio - 1.0) > 1e-12:
        return "joint_output_encoder_requires_unit_gear_ratio"
    if not isinstance(spec.harmonic_orders, tuple) or not spec.harmonic_orders:
        return "missing_harmonic_orders"
    if any(isinstance(k, bool) or not isinstance(k, int) or k < 1 for k in spec.harmonic_orders):
        return "invalid_harmonic_order"
    if len(set(spec.harmonic_orders)) != len(spec.harmonic_orders):
        return "duplicate_harmonic_order"
    return None

def _solve_pivoted(a, b, tolerance):
    n = len(b)
    m = [list(a[i]) + [b[i]] for i in range(n)]
    pivots = []
    for k in range(n):
        p = max(range(k, n), key=lambda i: abs(m[i][k]))
        pivot = abs(m[p][k])
        if pivot <= tolerance:
            return None, len(pivots), (min(pivots) / max(pivots) if pivots else 0.0)
        m[k], m[p] = m[p], m[k]
        pivots.append(pivot)
        d = m[k][k]
        for j in range(k, n + 1):
            m[k][j] /= d
        for i in range(n):
            if i == k:
                continue
            f = m[i][k]
            if f:
                for j in range(k, n + 1):
                    m[i][j] -= f * m[k][j]
    return [m[i][n] for i in range(n)], n, min(pivots) / max(pivots)

def fit_encoder_calibration(spec, observations, rank_tolerance=1e-10):
    reason = _validate_spec(spec)
    if reason:
        return _bad(reason)
    if not isinstance(observations, tuple) or not observations:
        return _bad("missing_observations")
    if not _finite(rank_tolerance) or rank_tolerance <= 0 or rank_tolerance >= 1:
        return _bad("invalid_rank_tolerance")
    p = 2 + 2 * len(spec.harmonic_orders)
    if len(observations) < p:
        return _bad("insufficient_observations", len(observations), p)
    rows, targets = [], []
    previous = 0
    windows = set()
    nominal = spec.direction * (2.0 * math.pi) / (spec.counts_per_revolution * spec.gear_ratio)
    for obs in observations:
        if not isinstance(obs, EncoderObservation):
            return _bad("invalid_observation_type", len(rows), p)
        if isinstance(obs.raw_count_unwrapped, bool) or not isinstance(obs.raw_count_unwrapped, int):
            return _bad("invalid_raw_count", len(rows), p)
        if not _finite(obs.reference_joint_angle_rad):
            return _bad("invalid_reference_angle", len(rows), p)
        if isinstance(obs.sequence, bool) or not isinstance(obs.sequence, int) or obs.sequence != previous + 1:
            return _bad("sequence_gap_or_regression", len(rows), p)
        if not isinstance(obs.sample_window_id, str) or not obs.sample_window_id or obs.sample_window_id in windows:
            return _bad("missing_or_duplicate_sample_window", len(rows), p)
        previous = obs.sequence
        windows.add(obs.sample_window_id)
        q0 = nominal * obs.raw_count_unwrapped
        phase = 2.0 * math.pi * (obs.raw_count_unwrapped % spec.counts_per_revolution) / spec.counts_per_revolution
        row = [1.0, q0]
        for order in spec.harmonic_orders:
            row.extend((math.sin(order * phase), math.cos(order * phase)))
        rows.append(row)
        targets.append(obs.reference_joint_angle_rad - q0)
    # Normalize columns before forming normal equations; all thresholds apply
    # to the dimensionless correlation/Gram matrix, not physical units.
    norms = [math.sqrt(sum(row[j] * row[j] for row in rows)) for j in range(p)]
    if any(not _finite(v) for v in norms):
        return _bad("non_finite_design_column", len(rows), p)
    # Preserve zero columns in the design matrix: they are evidence of
    # unobservable parameters and must be reported as rank deficiency.
    norms = [v if v > 1e-15 else 1.0 for v in norms]
    scaled = [[row[j] / norms[j] for j in range(p)] for row in rows]
    gram = [[sum(row[i] * row[j] for row in scaled) for j in range(p)] for i in range(p)]
    rhs = [sum(scaled[k][i] * targets[k] for k in range(len(rows))) for i in range(p)]
    solution, rank, pivot_ratio = _solve_pivoted(gram, rhs, rank_tolerance)
    if solution is None:
        return EncoderCalibration(False, "RANK_DEFICIENT", "calibration_design_not_locally_identifiable",
                                  nominal, None, None, (), len(rows), p, rank, pivot_ratio,
                                  None, None, math.pi / spec.counts_per_revolution / spec.gear_ratio,
                                  previous)
    coeff = [solution[j] / norms[j] for j in range(p)]
    residuals = [sum(rows[i][j] * coeff[j] for j in range(p)) - targets[i] for i in range(len(rows))]
    rms = math.sqrt(sum(x*x for x in residuals) / len(residuals))
    max_abs = max(abs(x) for x in residuals)
    harmonics = tuple((order, coeff[2+2*i], coeff[3+2*i]) for i, order in enumerate(spec.harmonic_orders))
    return EncoderCalibration(True, "FIT_COMPLETED", "synthetic_reference_fit_completed",
                              nominal, coeff[0], coeff[1], harmonics, len(rows), p, rank,
                              pivot_ratio, rms, max_abs,
                              math.pi / spec.counts_per_revolution / spec.gear_ratio,
                              previous)

def corrected_joint_angle(spec, calibration, raw_count_unwrapped):
    """Evaluate a fitted mapping for analysis only; does not write a controller."""
    if _validate_spec(spec) or not isinstance(calibration, EncoderCalibration) or not calibration.accepted:
        raise ValueError("valid spec and accepted calibration required")
    if isinstance(raw_count_unwrapped, bool) or not isinstance(raw_count_unwrapped, int):
        raise ValueError("raw_count_unwrapped must be an integer")
    q0 = calibration.nominal_joint_rad_per_count * raw_count_unwrapped
    phase = 2.0 * math.pi * (raw_count_unwrapped % spec.counts_per_revolution) / spec.counts_per_revolution
    correction = calibration.zero_offset_rad + calibration.scale_error_fraction * q0
    for order, sine, cosine in calibration.harmonic_coefficients_rad:
        correction += sine * math.sin(order * phase) + cosine * math.cos(order * phase)
    return q0 + correction
