"""Offline RS-422 differential encoder electrical-margin contract checker."""
from dataclasses import dataclass


_MAX_EXACT_INTEGER = 2**53


@dataclass(frozen=True)
class ElectricalConstraint:
    name: str
    unit: str
    observed: int
    required: int
    margin: int
    status: str


@dataclass(frozen=True)
class DifferentialElectricalAssessment:
    accepted: bool
    status: str
    reason: str
    differential_min_at_receiver_mv: int | None
    differential_max_at_receiver_mv: int | None
    receiver_common_mode_min_mv: int | None
    receiver_common_mode_max_mv: int | None
    receiver_pin_min_mv: int | None
    receiver_pin_max_mv: int | None
    constraints: tuple[ElectricalConstraint, ...]


def _invalid(reason):
    return DifferentialElectricalAssessment(
        False, "INDETERMINATE", reason, None, None, None, None, None, None, ()
    )


def _integer(value):
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and -_MAX_EXACT_INTEGER <= value <= _MAX_EXACT_INTEGER
    )


def _constraint(name, unit, observed, required, relation):
    if relation == "min":
        margin = observed - required
        passed = observed >= required
    else:
        margin = required - observed
        passed = observed <= required
    return ElectricalConstraint(
        name, unit, observed, required, margin, "PASS" if passed else "FAIL"
    )


def assess_rs422_differential_electrical_margin(
    driver_min_vod_mv,
    driver_max_vod_mv,
    receiver_max_abs_threshold_mv,
    receiver_max_abs_differential_mv,
    differential_noise_peak_mv,
    differential_offset_abs_max_mv,
    driver_common_mode_min_mv,
    driver_common_mode_max_mv,
    ground_offset_min_mv,
    ground_offset_max_mv,
    common_mode_noise_peak_mv,
    receiver_common_mode_min_mv,
    receiver_common_mode_max_mv,
    receiver_pin_min_mv,
    receiver_pin_max_mv,
):
    """Check declared worst-case RS-422 electrical bounds in integer mV.

    Driver VOD bounds MUST already be guaranteed at the actual total load
    (receiver input(s), termination, and any other specified load). This
    checker does not calculate cable impedance, termination, reflections,
    attenuation, EMC, isolation, or transient behavior.

    Differential uncertainty is conservatively added by interval arithmetic.
    Driver common-mode, ground-potential offset, and common-mode noise are
    independently bounded and combined as intervals. Receiver pin bounds use
    the conservative envelope VCM +/- |VID|max/2.
    """
    values = {
        "driver_min_vod_mv": driver_min_vod_mv,
        "driver_max_vod_mv": driver_max_vod_mv,
        "receiver_max_abs_threshold_mv": receiver_max_abs_threshold_mv,
        "receiver_max_abs_differential_mv": receiver_max_abs_differential_mv,
        "differential_noise_peak_mv": differential_noise_peak_mv,
        "differential_offset_abs_max_mv": differential_offset_abs_max_mv,
        "driver_common_mode_min_mv": driver_common_mode_min_mv,
        "driver_common_mode_max_mv": driver_common_mode_max_mv,
        "ground_offset_min_mv": ground_offset_min_mv,
        "ground_offset_max_mv": ground_offset_max_mv,
        "common_mode_noise_peak_mv": common_mode_noise_peak_mv,
        "receiver_common_mode_min_mv": receiver_common_mode_min_mv,
        "receiver_common_mode_max_mv": receiver_common_mode_max_mv,
        "receiver_pin_min_mv": receiver_pin_min_mv,
        "receiver_pin_max_mv": receiver_pin_max_mv,
    }
    for name, value in values.items():
        if not _integer(value):
            return _invalid(f"invalid_{name}")

    nonnegative = (
        "driver_min_vod_mv", "driver_max_vod_mv",
        "receiver_max_abs_threshold_mv", "receiver_max_abs_differential_mv",
        "differential_noise_peak_mv", "differential_offset_abs_max_mv",
        "common_mode_noise_peak_mv",
    )
    for name in nonnegative:
        if values[name] < 0:
            return _invalid(f"negative_{name}")

    if driver_min_vod_mv <= 0 or driver_max_vod_mv < driver_min_vod_mv:
        return _invalid("invalid_driver_vod_range")
    if receiver_max_abs_threshold_mv <= 0:
        return _invalid("invalid_receiver_threshold")
    if receiver_max_abs_differential_mv <= 0:
        return _invalid("invalid_receiver_differential_limit")
    if driver_common_mode_min_mv > driver_common_mode_max_mv:
        return _invalid("reversed_driver_common_mode_range")
    if ground_offset_min_mv > ground_offset_max_mv:
        return _invalid("reversed_ground_offset_range")
    if receiver_common_mode_min_mv > receiver_common_mode_max_mv:
        return _invalid("reversed_receiver_common_mode_range")
    if receiver_pin_min_mv >= receiver_pin_max_mv:
        return _invalid("invalid_receiver_pin_range")

    diff_uncertainty = differential_noise_peak_mv + differential_offset_abs_max_mv
    diff_min = driver_min_vod_mv - diff_uncertainty
    diff_max = driver_max_vod_mv + diff_uncertainty

    cm_min = (
        driver_common_mode_min_mv + ground_offset_min_mv
        - common_mode_noise_peak_mv
    )
    cm_max = (
        driver_common_mode_max_mv + ground_offset_max_mv
        + common_mode_noise_peak_mv
    )

    # Conservative independent interval envelope for either receiver input pin.
    pin_min = cm_min - (diff_max + 1) // 2
    pin_max = cm_max + (diff_max + 1) // 2

    constraints = (
        _constraint("receiver_differential_minimum", "mV", diff_min,
                    receiver_max_abs_threshold_mv, "min"),
        _constraint("receiver_differential_absolute_maximum", "mV", diff_max,
                    receiver_max_abs_differential_mv, "max"),
        _constraint("receiver_common_mode_minimum", "mV", cm_min,
                    receiver_common_mode_min_mv, "min"),
        _constraint("receiver_common_mode_maximum", "mV", cm_max,
                    receiver_common_mode_max_mv, "max"),
        _constraint("receiver_pin_minimum", "mV", pin_min,
                    receiver_pin_min_mv, "min"),
        _constraint("receiver_pin_maximum", "mV", pin_max,
                    receiver_pin_max_mv, "max"),
    )
    compatible = all(item.status == "PASS" for item in constraints)
    return DifferentialElectricalAssessment(
        True,
        "COMPATIBLE" if compatible else "INCOMPATIBLE",
        "all_declared_electrical_constraints_satisfied"
        if compatible else "one_or_more_declared_electrical_constraints_violated",
        diff_min, diff_max, cm_min, cm_max, pin_min, pin_max, constraints,
    )
