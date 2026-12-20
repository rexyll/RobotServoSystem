"""Offline deterministic bounds for interval-average velocity vs midpoint velocity."""
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class DynamicRepresentativeness:
    accepted: bool
    status: str
    reason: str
    interval_duration_ns: int
    midpoint_reference: str
    acceleration_bound_rad_s2: float | None
    jerk_bound_rad_s3: float | None
    acceleration_only_error_bound_rad_s: float | None
    jerk_only_error_bound_rad_s: float | None
    selected_error_bound_rad_s: float
    selected_bound_basis: str

def _invalid(reason):
    return DynamicRepresentativeness(False, "INDETERMINATE", reason, 0, "interval_midpoint", None, None, None, None, 0.0, "NONE")

def _valid_bound(v):
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(float(v)) and float(v) >= 0.0

def bound_interval_average_to_midpoint(interval_duration_ns, acceleration_bound_rad_s2=None, jerk_bound_rad_s3=None):
    """For centered interval T: acceleration bound A*T/4; jerk bound J*T^2/24."""
    if isinstance(interval_duration_ns, bool) or not isinstance(interval_duration_ns, int) or interval_duration_ns <= 0 or interval_duration_ns > 2**53:
        return _invalid("invalid_interval_duration_ns")
    if acceleration_bound_rad_s2 is None and jerk_bound_rad_s3 is None:
        return _invalid("at_least_one_motion_derivative_bound_required")
    if acceleration_bound_rad_s2 is not None and not _valid_bound(acceleration_bound_rad_s2):
        return _invalid("invalid_acceleration_bound")
    if jerk_bound_rad_s3 is not None and not _valid_bound(jerk_bound_rad_s3):
        return _invalid("invalid_jerk_bound")
    t = interval_duration_ns / 1e9
    a = float(acceleration_bound_rad_s2) * t / 4.0 if acceleration_bound_rad_s2 is not None else None
    j = float(jerk_bound_rad_s3) * t * t / 24.0 if jerk_bound_rad_s3 is not None else None
    candidates = [(v, n) for v, n in ((a, "ACCELERATION_A_T_OVER_4"), (j, "JERK_J_T2_OVER_24")) if v is not None]
    selected, basis = min(candidates, key=lambda item: item[0])
    if not all(math.isfinite(v) for v, _ in candidates):
        return _invalid("bound_arithmetic_overflow")
    return DynamicRepresentativeness(True, "BOUND_AVAILABLE", "bound_valid_for_declared_interval", interval_duration_ns, "interval_midpoint", float(acceleration_bound_rad_s2) if acceleration_bound_rad_s2 is not None else None, float(jerk_bound_rad_s3) if jerk_bound_rad_s3 is not None else None, a, j, selected, basis)
