"""Offline reference primitive: alpha-beta PMSM current SMO.

This is a deliberately simplified diagnostic observer, not production firmware.
It separates the pre-correction prediction residual from the sliding correction.
The correction uses measured current and can therefore be contaminated by sensor
faults; only the current-sample pre-correction residual is not absorbed by that
same sample's injection. Future state drift still requires monitoring.
"""
from dataclasses import dataclass
from math import isfinite
from typing import Tuple


@dataclass(frozen=True)
class AlphaBetaModel:
    resistance_ohm: float
    inductance_h: float
    sample_time_s: float

    def validate(self) -> None:
        values = (self.resistance_ohm, self.inductance_h, self.sample_time_s)
        if not all(isfinite(v) for v in values):
            raise ValueError("model parameters must be finite")
        if self.resistance_ohm <= 0 or self.inductance_h <= 0 or self.sample_time_s <= 0:
            raise ValueError("R, L and sample time must be positive")


@dataclass(frozen=True)
class ObserverStep:
    predicted: Tuple[float, float]
    residual: Tuple[float, float]
    corrected: Tuple[float, float]


def _sat(value: float) -> float:
    return max(-1.0, min(1.0, value))


class SlidingCurrentObserver:
    """Euler SMO for a simplified isotropic alpha-beta current model."""

    def __init__(self, model: AlphaBetaModel, initial_current=(0.0, 0.0),
                 injection_gain_a_per_s: float = 0.0, boundary_a: float = 0.1):
        model.validate()
        if len(initial_current) != 2 or not all(isfinite(v) for v in initial_current):
            raise ValueError("initial current must contain two finite values")
        if not isfinite(injection_gain_a_per_s) or injection_gain_a_per_s < 0:
            raise ValueError("injection gain must be finite and non-negative")
        if not isfinite(boundary_a) or boundary_a <= 0:
            raise ValueError("boundary must be finite and positive")
        self.model = model
        self.current = (float(initial_current[0]), float(initial_current[1]))
        self.gain = float(injection_gain_a_per_s)
        self.boundary = float(boundary_a)

    def step(self, voltage_ab, back_emf_ab, measured_current) -> ObserverStep:
        vectors = (voltage_ab, back_emf_ab, measured_current)
        if any(len(v) != 2 or not all(isfinite(x) for x in v) for v in vectors):
            raise ValueError("voltage, back-EMF and measured current must be finite 2-vectors")

        r_over_l = self.model.resistance_ohm / self.model.inductance_h
        inv_l = 1.0 / self.model.inductance_h
        ts = self.model.sample_time_s
        predicted = tuple(
            self.current[j] + ts * (
                -r_over_l * self.current[j]
                + inv_l * (voltage_ab[j] - back_emf_ab[j])
            ) for j in range(2)
        )
        residual = tuple(float(measured_current[j]) - predicted[j] for j in range(2))
        corrected = tuple(
            predicted[j] + ts * self.gain * _sat(residual[j] / self.boundary)
            for j in range(2)
        )
        self.current = corrected
        return ObserverStep(predicted, residual, corrected)
