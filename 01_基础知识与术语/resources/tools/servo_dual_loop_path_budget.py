"""Offline budget checks for a canonical dual-encoder dual-loop feedback layout.

This checks declared feedback-path sampling and pure-delay phase-lag budgets.
It does not model the plant/controller, calculate phase margin, tune a drive,
or certify stability.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class FeedbackPath:
    path_id: str
    loop_role: str
    sensor_side: str
    reference_clock_id: str
    alignment_revision: str
    sample_rate_hz: float
    crossover_frequency_hz: float
    feedback_age_ns: int
    filter_group_delay_ns: int
    filter_delay_already_in_age: bool
    minimum_sample_rate_ratio: float
    maximum_delay_phase_lag_deg: float


@dataclass(frozen=True)
class PathBudget:
    path_id: str
    loop_role: str
    sensor_side: str
    effective_feedback_age_ns: int
    sample_rate_ratio: float
    delay_phase_lag_deg: float
    minimum_sample_rate_ratio: float
    maximum_delay_phase_lag_deg: float
    violations: tuple


@dataclass(frozen=True)
class DualLoopBudgetAssessment:
    accepted: bool
    status: str
    reason: str
    reference_clock_id: str
    alignment_revision: str
    main_position_path: object
    auxiliary_velocity_path: object
    feedback_age_skew_ns: int
    maximum_feedback_age_skew_ns: int
    violations: tuple
    stability_assessed: bool


def _finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


def _label(value):
    return (
        isinstance(value, str) and bool(value) and value == value.strip()
        and len(value) <= 128
        and not any(ord(ch) < 32 or ord(ch) == 127 for ch in value)
    )


def _invalid(reason):
    return DualLoopBudgetAssessment(
        False, "INDETERMINATE", reason, "", "", None, None, 0, 0,
        (reason,), False
    )


def _path_budget(path):
    if not isinstance(path, FeedbackPath):
        return None, "invalid_feedback_path_type"
    for value, reason in (
        (path.path_id, "invalid_path_id"),
        (path.loop_role, "invalid_loop_role"),
        (path.sensor_side, "invalid_sensor_side"),
        (path.reference_clock_id, "invalid_reference_clock_id"),
        (path.alignment_revision, "invalid_alignment_revision"),
    ):
        if not _label(value):
            return None, reason
    if not _finite(path.sample_rate_hz) or path.sample_rate_hz <= 0:
        return None, "invalid_sample_rate"
    if not _finite(path.crossover_frequency_hz) or path.crossover_frequency_hz <= 0:
        return None, "invalid_crossover_frequency"
    for value, reason in (
        (path.feedback_age_ns, "invalid_feedback_age"),
        (path.filter_group_delay_ns, "invalid_filter_group_delay"),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return None, reason
    if not isinstance(path.filter_delay_already_in_age, bool):
        return None, "invalid_filter_delay_inclusion_flag"
    if not _finite(path.minimum_sample_rate_ratio) or path.minimum_sample_rate_ratio < 0:
        return None, "invalid_minimum_sample_rate_ratio"
    if not _finite(path.maximum_delay_phase_lag_deg) or path.maximum_delay_phase_lag_deg < 0:
        return None, "invalid_maximum_delay_phase_lag"

    effective_age = path.feedback_age_ns
    if not path.filter_delay_already_in_age:
        effective_age += path.filter_group_delay_ns
    ratio = path.sample_rate_hz / path.crossover_frequency_hz
    phase_lag = 360.0 * path.crossover_frequency_hz * (effective_age / 1_000_000_000.0)
    if not math.isfinite(ratio) or not math.isfinite(phase_lag):
        return None, "feedback_path_arithmetic_overflow"
    violations = []
    if ratio < path.minimum_sample_rate_ratio:
        violations.append("sample_rate_ratio_below_budget")
    if phase_lag > path.maximum_delay_phase_lag_deg:
        violations.append("delay_phase_lag_exceeds_budget")
    return PathBudget(
        path.path_id, path.loop_role, path.sensor_side, effective_age, ratio,
        phase_lag, float(path.minimum_sample_rate_ratio),
        float(path.maximum_delay_phase_lag_deg), tuple(violations)
    ), None


def assess_dual_loop_path_budgets(
    main_position_path,
    auxiliary_velocity_path,
    maximum_feedback_age_skew_ns,
):
    """Evaluate declared budgets for a reference dual-loop encoder arrangement.

    Reference arrangement: load-side encoder closes the main position loop;
    motor-side encoder supplies the auxiliary velocity loop. A drive may use a
    different architecture; that must be represented and assessed separately.

    Pure-delay phase contribution at a declared crossover frequency:
      phase_lag_deg = 360 * crossover_hz * effective_feedback_age_seconds

    effective_feedback_age adds filter group delay only when the supplied age
    is declared not to include it. A scalar group delay is valid only at the
    declared evaluation frequency or as a conservative bound over the relevant
    operating band. It must not be inferred from a cutoff frequency alone.

    minimum_sample_rate_ratio and phase-lag limits are caller-declared budgets;
    no universal tuning threshold is imposed. The result is not a stability
    or phase-margin assessment.
    """
    if (
        isinstance(maximum_feedback_age_skew_ns, bool)
        or not isinstance(maximum_feedback_age_skew_ns, int)
        or maximum_feedback_age_skew_ns < 0
    ):
        return _invalid("invalid_maximum_feedback_age_skew")

    main, error = _path_budget(main_position_path)
    if error:
        return _invalid("main_position_" + error)
    auxiliary, error = _path_budget(auxiliary_velocity_path)
    if error:
        return _invalid("auxiliary_velocity_" + error)

    if main.path_id == auxiliary.path_id:
        return _invalid("feedback_path_ids_must_be_distinct")
    if main.loop_role != "main_position" or main.sensor_side != "load":
        return _invalid("main_position_path_must_use_load_side_encoder")
    if auxiliary.loop_role != "auxiliary_velocity" or auxiliary.sensor_side != "motor":
        return _invalid("auxiliary_velocity_path_must_use_motor_side_encoder")
    if main_position_path.reference_clock_id != auxiliary_velocity_path.reference_clock_id:
        return _invalid("reference_clock_mismatch")
    if main_position_path.alignment_revision != auxiliary_velocity_path.alignment_revision:
        return _invalid("alignment_revision_mismatch")

    skew = abs(main.effective_feedback_age_ns - auxiliary.effective_feedback_age_ns)
    violations = list(main.violations) + list(auxiliary.violations)
    if skew > maximum_feedback_age_skew_ns:
        violations.append("feedback_age_skew_exceeds_budget")
    if violations:
        return DualLoopBudgetAssessment(
            False, "FEEDBACK_PATH_BUDGET_EXCEEDED",
            "one_or_more_declared_feedback_path_budgets_exceeded",
            main_position_path.reference_clock_id,
            main_position_path.alignment_revision,
            main, auxiliary, skew, maximum_feedback_age_skew_ns,
            tuple(violations), False
        )
    return DualLoopBudgetAssessment(
        True, "WITHIN_DECLARED_FEEDBACK_PATH_BUDGETS",
        "all_declared_path_budgets_satisfied",
        main_position_path.reference_clock_id,
        main_position_path.alignment_revision,
        main, auxiliary, skew, maximum_feedback_age_skew_ns, (), False
    )
