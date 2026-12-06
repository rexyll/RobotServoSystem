"""Offline reference for bounded SMO gain adaptation and residual-threshold diagnosis.

This is a synthetic, scalar diagnostic example. It is not a PMSM plant model,
a target-firmware implementation, or a safety-rated protective function.
"""
from dataclasses import dataclass
from enum import Enum
from math import isfinite
from statistics import median
from typing import Iterable, Optional, Sequence


def clamp(value: float, low: float, high: float) -> float:
    return min(max(value, low), high)


@dataclass
class GainConfig:
    gain_min: float = 0.5
    gain_max: float = 8.0
    initial_gain: float = 2.0
    adaptation_rate: float = 0.8
    leakage_rate: float = 0.15
    target_error: float = 0.03
    noise_deadband: float = 0.01
    max_gain_rate: float = 2.0
    dt: float = 0.01

    def validate(self) -> None:
        values = (self.gain_min, self.gain_max, self.initial_gain,
                  self.adaptation_rate, self.leakage_rate, self.target_error,
                  self.noise_deadband, self.max_gain_rate, self.dt)
        if not all(isfinite(x) for x in values):
            raise ValueError("all gain parameters must be finite")
        if self.gain_min <= 0 or self.gain_max <= self.gain_min:
            raise ValueError("invalid gain bounds")
        if not self.gain_min <= self.initial_gain <= self.gain_max:
            raise ValueError("initial gain outside bounds")
        if min(self.adaptation_rate, self.leakage_rate,
               self.target_error, self.noise_deadband,
               self.max_gain_rate) < 0 or self.dt <= 0:
            raise ValueError("rates, targets and deadband must be non-negative; dt > 0")


class AdaptiveGain:
    """Projected, rate-limited gain adaptation with leakage and freeze support."""

    def __init__(self, config: GainConfig):
        config.validate()
        self.config = config
        self.gain = config.initial_gain

    def update(self, sliding_error: float, *, enabled: bool = True) -> float:
        if not isfinite(sliding_error):
            raise ValueError("sliding_error must be finite")
        if not enabled:
            return self.gain
        c = self.config
        magnitude = abs(sliding_error)
        if magnitude > max(c.target_error, c.noise_deadband):
            rate = c.adaptation_rate * (magnitude - c.target_error)
        else:
            rate = -c.leakage_rate * (self.gain - c.gain_min)
        rate = clamp(rate, -c.max_gain_rate, c.max_gain_rate)
        self.gain = clamp(self.gain + c.dt * rate, c.gain_min, c.gain_max)
        return self.gain


def robust_location_scale(samples: Sequence[float], scale_floor: float = 1e-9):
    """Median and Gaussian-consistent MAD scale; robust to isolated outliers."""
    if len(samples) < 3:
        raise ValueError("at least three healthy samples are required")
    if not all(isfinite(x) for x in samples) or scale_floor <= 0:
        raise ValueError("samples must be finite and scale_floor > 0")
    center = median(samples)
    mad = median([abs(x - center) for x in samples])
    return center, max(1.4826 * mad, scale_floor)


class DiagnosticState(str, Enum):
    HEALTHY = "healthy"
    SUSPECT = "suspect"
    CONFIRMED = "confirmed"
    RECOVERY = "recovery"


@dataclass
class ThresholdConfig:
    sigma_multiplier: float = 5.0
    threshold_floor: float = 0.05
    release_ratio: float = 0.6
    confirm_count: int = 4
    recovery_count: int = 8

    def validate(self):
        if (not isfinite(self.sigma_multiplier) or self.sigma_multiplier <= 0
                or not isfinite(self.threshold_floor) or self.threshold_floor <= 0
                or not 0 < self.release_ratio < 1
                or self.confirm_count < 1 or self.recovery_count < 1):
            raise ValueError("invalid threshold configuration")


class ResidualMonitor:
    """Fixed robust baseline threshold with persistence and hysteresis.

    Baseline learning is intentionally outside this class: caller supplies
    healthy-window samples. This avoids silently adapting the threshold during
    a developing fault.
    """

    def __init__(self, healthy_samples: Sequence[float],
                 config: Optional[ThresholdConfig] = None):
        self.config = config or ThresholdConfig()
        self.config.validate()
        self.center, self.scale = robust_location_scale(healthy_samples)
        self.threshold = max(self.config.threshold_floor,
                             self.config.sigma_multiplier * self.scale)
        self.state = DiagnosticState.HEALTHY
        self._high_count = 0
        self._low_count = 0

    def update(self, residual: float) -> DiagnosticState:
        if not isfinite(residual):
            raise ValueError("residual must be finite")
        deviation = abs(residual - self.center)
        release = self.threshold * self.config.release_ratio

        if self.state == DiagnosticState.HEALTHY:
            if deviation > self.threshold:
                self.state = DiagnosticState.SUSPECT
                self._high_count = 1
                if self._high_count >= self.config.confirm_count:
                    self.state = DiagnosticState.CONFIRMED
                    self._low_count = 0
        elif self.state == DiagnosticState.SUSPECT:
            if deviation > self.threshold:
                self._high_count += 1
                if self._high_count >= self.config.confirm_count:
                    self.state = DiagnosticState.CONFIRMED
                    self._low_count = 0
            else:
                self.state = DiagnosticState.HEALTHY
                self._high_count = 0
        elif self.state == DiagnosticState.CONFIRMED:
            if deviation < release:
                self._low_count += 1
                if self._low_count >= self.config.recovery_count:
                    self.state = DiagnosticState.RECOVERY
            else:
                self._low_count = 0
        elif self.state == DiagnosticState.RECOVERY:
            if deviation > self.threshold:
                self.state = DiagnosticState.CONFIRMED
                self._low_count = 0
            else:
                self.state = DiagnosticState.HEALTHY
                self._high_count = 0
                self._low_count = 0
        return self.state


def evaluate_detection(states: Iterable[DiagnosticState],
                       fault_flags: Iterable[bool]):
    """Compute sample-level TPR/FPR for synthetic labelled streams."""
    states = list(states)
    flags = list(fault_flags)
    if len(states) != len(flags) or not states:
        raise ValueError("states and fault_flags must have equal non-zero length")
    predicted = [s in (DiagnosticState.CONFIRMED, DiagnosticState.RECOVERY)
                 for s in states]
    tp = sum(p and f for p, f in zip(predicted, flags))
    fp = sum(p and not f for p, f in zip(predicted, flags))
    fn = sum((not p) and f for p, f in zip(predicted, flags))
    tn = sum((not p) and (not f) for p, f in zip(predicted, flags))
    return {
        "true_positive": tp, "false_positive": fp,
        "false_negative": fn, "true_negative": tn,
        "tpr": tp / (tp + fn) if tp + fn else 0.0,
        "fpr": fp / (fp + tn) if fp + tn else 0.0,
    }
