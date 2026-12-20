"""Offline hysteretic M/T estimator selection state machine."""
from dataclasses import dataclass

@dataclass(frozen=True)
class HysteresisConfig:
    m_to_t_below_counts: int
    t_to_m_at_or_above_counts: int
    confirmation_samples: int
    minimum_dwell_ns: int

@dataclass(frozen=True)
class SelectionDecision:
    state: str
    previous_state: str
    switched: bool
    status: str
    reason: str
    consecutive_qualifying_samples: int
    last_switch_time_ns: int | None

def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)

def _valid_config(c):
    return (isinstance(c, HysteresisConfig)
        and _is_int(c.m_to_t_below_counts) and c.m_to_t_below_counts >= 0
        and _is_int(c.t_to_m_at_or_above_counts) and c.t_to_m_at_or_above_counts > c.m_to_t_below_counts
        and _is_int(c.confirmation_samples) and 1 <= c.confirmation_samples <= 1000
        and _is_int(c.minimum_dwell_ns) and c.minimum_dwell_ns >= 0)

def update_hysteretic_selector(state, last_switch_time_ns, consecutive_qualifying_samples,
        sample_time_ns, m_count_abs, t_candidate_eligible, current_estimator_eligible, config):
    if state not in ("M", "T"):
        raise ValueError("state_must_be_M_or_T")
    if not _valid_config(config):
        raise ValueError("invalid_hysteresis_config")
    if not _is_int(sample_time_ns) or sample_time_ns < 0:
        raise ValueError("invalid_sample_time")
    if last_switch_time_ns is not None and (not _is_int(last_switch_time_ns)
            or last_switch_time_ns < 0 or last_switch_time_ns > sample_time_ns):
        raise ValueError("invalid_last_switch_time")
    if not _is_int(consecutive_qualifying_samples) or not 0 <= consecutive_qualifying_samples < config.confirmation_samples:
        raise ValueError("invalid_consecutive_sample_count")
    if not _is_int(m_count_abs) or m_count_abs < 0:
        raise ValueError("invalid_m_count")
    if not isinstance(t_candidate_eligible, bool) or not isinstance(current_estimator_eligible, bool):
        raise ValueError("eligibility_flags_must_be_boolean")

    def result(new_state, switched, status, reason, count, last):
        return SelectionDecision(new_state, state, switched, status, reason, count, last)

    if not current_estimator_eligible:
        return result(state, False, "INDETERMINATE", "current_estimator_not_eligible", 0, last_switch_time_ns)
    if last_switch_time_ns is not None and sample_time_ns - last_switch_time_ns < config.minimum_dwell_ns:
        return result(state, False, "HELD", "minimum_dwell_active", 0, last_switch_time_ns)

    if state == "M":
        if m_count_abs >= config.m_to_t_below_counts:
            return result(state, False, "HELD", "m_to_t_threshold_not_crossed", 0, last_switch_time_ns)
        if not t_candidate_eligible:
            return result(state, False, "INDETERMINATE", "t_candidate_not_eligible", 0, last_switch_time_ns)
        candidate = "T"
    else:
        if m_count_abs < config.t_to_m_at_or_above_counts:
            return result(state, False, "HELD", "t_to_m_threshold_not_crossed", 0, last_switch_time_ns)
        candidate = "M"

    count = consecutive_qualifying_samples + 1
    if count < config.confirmation_samples:
        return result(state, False, "CONFIRMING", "consecutive_confirmation_pending", count, last_switch_time_ns)
    return result(candidate, True, "SWITCHED", "hysteresis_and_confirmation_satisfied", 0, sample_time_ns)
