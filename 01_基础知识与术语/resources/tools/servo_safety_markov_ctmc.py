#!/usr/bin/env python3
"""Educational CTMC demonstrator for servo safety subsystem studies.

This program evaluates a user-specified continuous-time Markov chain (CTMC)
using uniformization. The included example is a deliberately simplified,
non-diagnostic 1oo2 dangerous-failure model with a beta-factor common-cause
transition. It is NOT an implementation of ISO/TR 13849-3:2026 equations,
IEC 62061 Annex H, SISTEMA, or a safety certification tool.

Only Python's standard library is required.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil, exp, isfinite
from typing import Iterable, Sequence


@dataclass(frozen=True)
class Transition:
    """One CTMC transition; rate is expressed per hour."""

    source: str
    destination: str
    rate_per_hour: float


def _validate_model(
    states: Sequence[str],
    transitions: Iterable[Transition],
    initial_state: str,
    mission_time_hours: float,
) -> tuple[list[str], list[Transition]]:
    state_list = list(states)
    if not state_list:
        raise ValueError("at least one state is required")
    if any(not isinstance(state, str) or not state for state in state_list):
        raise ValueError("state names must be non-empty strings")
    if len(set(state_list)) != len(state_list):
        raise ValueError("state names must be unique")
    if initial_state not in state_list:
        raise ValueError("initial_state is not present in states")
    if not isfinite(mission_time_hours) or mission_time_hours <= 0:
        raise ValueError("mission_time_hours must be finite and > 0")

    checked = list(transitions)
    valid = set(state_list)
    for item in checked:
        if item.source not in valid or item.destination not in valid:
            raise ValueError("transition references an unknown state")
        if item.source == item.destination:
            raise ValueError("self-transitions are not supported; use an exit rate")
        if not isfinite(item.rate_per_hour) or item.rate_per_hour < 0:
            raise ValueError("transition rates must be finite and >= 0")
    return state_list, checked


def _row_vector_times_matrix(vector: list[float], matrix: list[list[float]]) -> list[float]:
    size = len(vector)
    result = [0.0] * size
    for i, probability in enumerate(vector):
        if probability == 0.0:
            continue
        row = matrix[i]
        for j, value in enumerate(row):
            result[j] += probability * value
    return result


def transient_distribution(
    states: Sequence[str],
    transitions: Iterable[Transition],
    initial_state: str,
    mission_time_hours: float,
    *,
    tolerance: float = 1e-14,
    max_total_poisson_mean: float = 1e7,
) -> dict[str, float]:
    """Return state probabilities at mission end using CTMC uniformization.

    The generator uses row-vector convention p(t) = p(0) exp(Q t).
    Uniformization splits long intervals so each Poisson mean is <= 8. The
    geometric remainder bound truncates each Poisson series at the requested
    tolerance. The solver is intended for small/medium teaching models, not
    certification.
    """
    state_list, checked = _validate_model(
        states, transitions, initial_state, mission_time_hours
    )
    if not isfinite(tolerance) or tolerance <= 0 or tolerance >= 1:
        raise ValueError("tolerance must be finite and between 0 and 1")
    if not isfinite(max_total_poisson_mean) or max_total_poisson_mean <= 0:
        raise ValueError("max_total_poisson_mean must be finite and > 0")

    index = {name: i for i, name in enumerate(state_list)}
    size = len(state_list)
    generator = [[0.0] * size for _ in range(size)]
    for item in checked:
        i = index[item.source]
        j = index[item.destination]
        generator[i][j] += item.rate_per_hour
        generator[i][i] -= item.rate_per_hour

    max_exit_rate = max(-generator[i][i] for i in range(size))
    probabilities = [0.0] * size
    probabilities[index[initial_state]] = 1.0
    if max_exit_rate == 0.0:
        return {name: probabilities[i] for i, name in enumerate(state_list)}

    total_mean = max_exit_rate * mission_time_hours
    if total_mean > max_total_poisson_mean:
        raise ValueError(
            "rate × mission time exceeds configured workload limit; "
            "rescale the model or use a validated numerical package"
        )

    steps = max(1, ceil(total_mean / 8.0))
    interval = mission_time_hours / steps
    poisson_mean = max_exit_rate * interval

    # P = I + Q / nu is stochastic for nu >= max exit rate.
    embedded = [[0.0] * size for _ in range(size)]
    for i in range(size):
        for j in range(size):
            value = (1.0 if i == j else 0.0) + generator[i][j] / max_exit_rate
            if value < -1e-13:
                raise ArithmeticError("uniformized transition matrix is negative")
            embedded[i][j] = max(0.0, value)
        row_sum = sum(embedded[i])
        if abs(row_sum - 1.0) > 1e-11:
            raise ArithmeticError("uniformized transition matrix is not stochastic")

    for _ in range(steps):
        term_vector = probabilities[:]
        weight = exp(-poisson_mean)
        accumulated = [weight * x for x in term_vector]
        k = 0
        while True:
            k += 1
            term_vector = _row_vector_times_matrix(term_vector, embedded)
            weight *= poisson_mean / k
            for j in range(size):
                accumulated[j] += weight * term_vector[j]

            # Bound the uncomputed Poisson tail by a geometric series.
            next_weight = weight * poisson_mean / (k + 1)
            ratio_bound = poisson_mean / (k + 2)
            if ratio_bound < 1.0:
                tail_bound = next_weight / (1.0 - ratio_bound)
                if tail_bound <= tolerance:
                    break
            if k > 1000:
                raise ArithmeticError("uniformization series did not converge")
        probabilities = accumulated

    total_probability = sum(probabilities)
    if abs(total_probability - 1.0) > max(1e-11, 10 * tolerance * steps):
        raise ArithmeticError(
            f"probability mass is not conserved: sum={total_probability:.17g}"
        )
    # Compensate only for accumulated floating-point/truncation residue.
    probabilities = [x / total_probability for x in probabilities]
    return {name: probabilities[i] for i, name in enumerate(state_list)}


def absorbing_failure_summary(
    states: Sequence[str],
    transitions: Iterable[Transition],
    initial_state: str,
    dangerous_absorbing_states: Sequence[str],
    mission_time_hours: float,
) -> dict[str, float]:
    """Calculate end-of-mission failure probability and its mission average.

    For an absorbing dangerous-failure set, cumulative probability in those
    states equals the probability of at least one dangerous system failure by
    mission end. Dividing by mission time gives a finite-mission average event
    frequency for this explicit model; it is not automatically a standard PFH/PFHd.
    """
    if not dangerous_absorbing_states:
        raise ValueError("at least one dangerous absorbing state is required")
    state_set = set(states)
    if any(state not in state_set for state in dangerous_absorbing_states):
        raise ValueError("dangerous state is not present in states")

    checked = list(transitions)
    dangerous = set(dangerous_absorbing_states)
    if any(item.source in dangerous and item.rate_per_hour > 0 for item in checked):
        raise ValueError("dangerous states must be absorbing in this summary")

    result = transient_distribution(
        states, checked, initial_state, mission_time_hours
    )
    probability = sum(result[state] for state in dangerous)
    return {
        "mission_end_dangerous_failure_probability": probability,
        "mission_average_frequency_per_hour": probability / mission_time_hours,
        "mission_time_hours": mission_time_hours,
    }


def demo() -> dict[str, object]:
    """Run a clearly synthetic 1oo2 no-diagnostics example."""
    lambda_d = 1.0e-7  # synthetic dangerous failure rate per channel, 1/h
    beta = 0.02        # synthetic beta-factor assumption; not device data
    mission_years = 20.0
    mission_hours = mission_years * 365.0 * 24.0

    states = ["BOTH_AVAILABLE", "ONE_CHANNEL_LATENT", "DANGEROUS_FAILURE"]
    transitions = [
        Transition("BOTH_AVAILABLE", "ONE_CHANNEL_LATENT", 2.0 * (1.0 - beta) * lambda_d),
        Transition("BOTH_AVAILABLE", "DANGEROUS_FAILURE", beta * lambda_d),
        Transition("ONE_CHANNEL_LATENT", "DANGEROUS_FAILURE", lambda_d),
    ]
    summary = absorbing_failure_summary(
        states,
        transitions,
        "BOTH_AVAILABLE",
        ["DANGEROUS_FAILURE"],
        mission_hours,
    )
    return {
        "model": "simplified non-diagnostic 1oo2 with beta-factor CCF",
        "status": "synthetic_educational_example_not_standard_calculation",
        "inputs": {
            "lambda_d_per_channel_per_hour": lambda_d,
            "beta_factor": beta,
            "mission_years": mission_years,
            "mission_hours": mission_hours,
        },
        "transitions": [
            {
                "from": item.source,
                "to": item.destination,
                "rate_per_hour": item.rate_per_hour,
            }
            for item in transitions
        ],
        "probabilities_at_mission_end": transient_distribution(
            states, transitions, "BOTH_AVAILABLE", mission_hours
        ),
        "summary": summary,
        "interpretation": (
            "Illustrative CTMC output only. No diagnostic coverage, proof-test, "
            "repair, test-channel, multi-axis dependency, systematic failure, "
            "or certified component data is modelled. Do not claim PL/SIL/PFHd."
        ),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(demo(), indent=2, ensure_ascii=False))
