"""Synthetic encoder feedback latency and filter group-delay budget analysis.

This module deliberately does not implement a real-time servo loop, encoder driver,
fieldbus stack, or safety function. All inputs are offline, declared quantities.
"""
from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class LatencyStage:
    name: str
    nominal_latency_ns: int
    jitter_bound_ns: int = 0


@dataclass(frozen=True)
class LatencyAssessment:
    accepted: bool
    status: str
    reason: str
    observed_sample_age_ns: int
    filter_group_delay_ns: float
    effective_feedback_age_ns: float
    pipeline_nominal_latency_ns: int
    pipeline_upper_bound_ns: int
    timestamp_uncertainty_ns: int
    violations: Tuple[str, ...]


def _valid_nonnegative_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def moving_average_group_delay_ns(window_length, sample_period_ns):
    """Linear-phase group delay of an M-sample causal boxcar moving average."""
    if (not isinstance(window_length, int) or isinstance(window_length, bool)
            or window_length < 1):
        raise ValueError("window_length_must_be_positive_integer")
    if not _valid_nonnegative_int(sample_period_ns) or sample_period_ns == 0:
        raise ValueError("sample_period_must_be_positive_integer")
    return (window_length - 1) * sample_period_ns / 2.0


def assess_feedback_latency(
    measurement_timestamp_ns,
    controller_consume_timestamp_ns,
    timestamp_uncertainty_ns,
    stages,
    max_pipeline_latency_ns,
    filter_group_delay_ns,
    filter_delay_already_in_timestamp,
    max_effective_feedback_age_ns,
    max_timestamp_uncertainty_ns,
):
    """Assess sample age and a separately budgeted processing pipeline.

    Timestamps must already share the same reference clock (e.g. after the
    56.456 mapping). The measurement timestamp denotes the physical sample
    event before any filter unless filter_delay_already_in_timestamp is true.
    Stage jitter bounds are added conservatively, not statistically combined.
    """
    def invalid(reason):
        return LatencyAssessment(
            False, "INDETERMINATE", reason, 0, 0.0, 0.0, 0, 0,
            0, (reason,)
        )

    if not _valid_nonnegative_int(measurement_timestamp_ns):
        return invalid("invalid_measurement_timestamp")
    if not _valid_nonnegative_int(controller_consume_timestamp_ns):
        return invalid("invalid_controller_consume_timestamp")
    if controller_consume_timestamp_ns < measurement_timestamp_ns:
        return invalid("controller_consume_precedes_measurement")
    if not _valid_nonnegative_int(timestamp_uncertainty_ns):
        return invalid("invalid_timestamp_uncertainty")
    if not _valid_nonnegative_int(max_pipeline_latency_ns):
        return invalid("invalid_pipeline_latency_budget")
    if not _valid_nonnegative_int(max_effective_feedback_age_ns):
        return invalid("invalid_feedback_age_budget")
    if not _valid_nonnegative_int(max_timestamp_uncertainty_ns):
        return invalid("invalid_timestamp_uncertainty_budget")
    if (not isinstance(filter_group_delay_ns, (int, float))
            or isinstance(filter_group_delay_ns, bool)
            or filter_group_delay_ns < 0
            or filter_group_delay_ns != filter_group_delay_ns
            or filter_group_delay_ns == float("inf")):
        return invalid("invalid_filter_group_delay")
    if not isinstance(filter_delay_already_in_timestamp, bool):
        return invalid("invalid_filter_delay_timestamp_semantics")
    if not isinstance(stages, (tuple, list)):
        return invalid("invalid_latency_stages")

    names = set()
    nominal = 0
    upper = 0
    for stage in stages:
        if not isinstance(stage, LatencyStage):
            return invalid("invalid_latency_stage_type")
        if not isinstance(stage.name, str) or not stage.name.strip():
            return invalid("invalid_latency_stage_name")
        if stage.name in names:
            return invalid("duplicate_latency_stage_name")
        names.add(stage.name)
        if not _valid_nonnegative_int(stage.nominal_latency_ns):
            return invalid("invalid_stage_nominal_latency")
        if not _valid_nonnegative_int(stage.jitter_bound_ns):
            return invalid("invalid_stage_jitter_bound")
        nominal += stage.nominal_latency_ns
        upper += stage.nominal_latency_ns + stage.jitter_bound_ns

    age = controller_consume_timestamp_ns - measurement_timestamp_ns
    delay = float(filter_group_delay_ns)
    effective_age = age if filter_delay_already_in_timestamp else age + delay
    violations = []
    if upper > max_pipeline_latency_ns:
        violations.append("pipeline_latency_budget_exceeded")
    if effective_age + timestamp_uncertainty_ns > max_effective_feedback_age_ns:
        violations.append("effective_feedback_age_budget_exceeded")
    if timestamp_uncertainty_ns > max_timestamp_uncertainty_ns:
        violations.append("timestamp_uncertainty_budget_exceeded")

    accepted = not violations
    status = "WITHIN_DECLARED_BUDGETS" if accepted else "BUDGET_EXCEEDED"
    reason = "all_declared_latency_and_freshness_budgets_met" if accepted else ";".join(violations)
    return LatencyAssessment(
        accepted, status, reason, age, delay, effective_age, nominal, upper,
        timestamp_uncertainty_ns, tuple(violations)
    )
