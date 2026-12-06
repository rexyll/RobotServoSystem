"""Offline reference primitives; not production firmware or a validated PMSM observer."""
from dataclasses import dataclass
from enum import Enum, auto
from math import cos, sin, sqrt
from typing import Sequence, Tuple


def clarke(ia: float, ib: float, ic: float) -> Tuple[float, float]:
    return (2.0 / 3.0) * (ia - 0.5 * ib - 0.5 * ic), (sqrt(3.0) / 3.0) * (ib - ic)


def park(alpha: float, beta: float, theta_e_rad: float) -> Tuple[float, float]:
    c, s = cos(theta_e_rad), sin(theta_e_rad)
    return alpha * c + beta * s, -alpha * s + beta * c


def current_sum_residual(ia: float, ib: float, ic: float) -> float:
    return ia + ib + ic


def phase_observer_residuals(measured: Sequence[float], estimated: Sequence[float]) -> Tuple[float, float, float]:
    if len(measured) != 3 or len(estimated) != 3:
        raise ValueError("exactly three phase currents are required")
    return tuple(float(m - e) for m, e in zip(measured, estimated))


@dataclass
class EWMANormalizer:
    alpha: float = 0.02
    mean: float = 0.0
    variance: float = 1.0
    initialized: bool = False

    def update(self, sample: float, *, healthy: bool) -> None:
        if not healthy:
            return
        x = float(sample)
        if not self.initialized:
            self.mean, self.variance, self.initialized = x, 0.0, True
            return
        delta = x - self.mean
        self.mean += self.alpha * delta
        self.variance = (1.0 - self.alpha) * (self.variance + self.alpha * delta * delta)

    def normalized_abs(self, sample: float, sigma_floor: float = 1e-6) -> float:
        sigma = max(sqrt(max(self.variance, 0.0)), sigma_floor)
        return abs(float(sample) - self.mean) / sigma


@dataclass
class AdaptiveThreshold:
    minimum: float = 3.0
    sigma_multiplier: float = 6.0
    margin: float = 0.0

    def value(self, normalizer: EWMANormalizer) -> float:
        return max(self.minimum, self.sigma_multiplier * sqrt(max(normalizer.variance, 0.0)) + self.margin)


class DiagnosticState(Enum):
    HEALTHY = auto()
    SUSPECT = auto()
    CONFIRMED = auto()


@dataclass
class PersistenceDetector:
    threshold: float
    clear_threshold: float
    confirm_samples: int
    clear_samples: int
    state: DiagnosticState = DiagnosticState.HEALTHY
    above: int = 0
    below: int = 0

    def __post_init__(self):
        if self.confirm_samples < 1 or self.clear_samples < 1:
            raise ValueError("sample counts must be positive")
        if self.clear_threshold > self.threshold:
            raise ValueError("clear threshold must not exceed trip threshold")

    def step(self, score: float) -> DiagnosticState:
        score = abs(float(score))
        if score >= self.threshold:
            self.above += 1
            self.below = 0
            if self.above >= self.confirm_samples:
                self.state = DiagnosticState.CONFIRMED
            elif self.state is DiagnosticState.HEALTHY:
                self.state = DiagnosticState.SUSPECT
        elif score <= self.clear_threshold:
            self.below += 1
            self.above = 0
            if self.below >= self.clear_samples:
                self.state = DiagnosticState.HEALTHY
        else:
            self.above = self.below = 0
        return self.state


def isolate_phase_by_observer(measured: Sequence[float], estimated: Sequence[float], margin: float):
    """Return candidate phase, residual tuple and isolation-valid flag.

    The observer must be independent of the potentially faulty measurement.
    """
    residuals = phase_observer_residuals(measured, estimated)
    ranked = sorted(enumerate(abs(x) for x in residuals), key=lambda item: item[1], reverse=True)
    valid = ranked[0][1] - ranked[1][1] >= margin
    phase = ("A", "B", "C")[ranked[0][0]] if valid else "UNKNOWN"
    return phase, residuals, valid


def dq_features(measured_abc: Sequence[float], theta_e_rad: float):
    if len(measured_abc) != 3:
        raise ValueError("exactly three phase currents are required")
    return park(*clarke(*map(float, measured_abc)), theta_e_rad)


def sliding_window_rms(samples: Sequence[float]) -> float:
    if not samples:
        raise ValueError("at least one sample is required")
    return sqrt(sum(float(x) * float(x) for x in samples) / len(samples))
