"""Scalar sampled-data sliding-mode error model for offline study only.

Not a PMSM plant model and not a stability certificate. The injection may use
the current measured error (zero delay) or the previous sample (one-step delay).
"""
from dataclasses import dataclass
from math import isfinite
from typing import Iterable, List


def _sat(x: float) -> float:
    return max(-1.0, min(1.0, x))


@dataclass
class DiscreteSMO:
    sample_time_s: float
    gain_per_s: float
    boundary: float
    delay_samples: int = 0
    error: float = 0.0
    previous_measured_error: float = 0.0

    def __post_init__(self):
        vals = (self.sample_time_s, self.gain_per_s, self.boundary, self.error)
        if not all(isfinite(v) for v in vals):
            raise ValueError("all parameters must be finite")
        if self.sample_time_s <= 0 or self.gain_per_s < 0 or self.boundary <= 0:
            raise ValueError("sample time and boundary must be positive; gain non-negative")
        if self.delay_samples not in (0, 1):
            raise ValueError("reference model supports only zero- or one-sample delay")

    def step(self, disturbance: float = 0.0, measurement_noise: float = 0.0,
             quantization_step: float = 0.0) -> float:
        if not all(isfinite(v) for v in (disturbance, measurement_noise, quantization_step)):
            raise ValueError("step inputs must be finite")
        if quantization_step < 0:
            raise ValueError("quantization step must be non-negative")

        measured = self.error + measurement_noise
        if quantization_step:
            measured = round(measured / quantization_step) * quantization_step
        injection_error = self.previous_measured_error if self.delay_samples else measured
        self.previous_measured_error = measured
        alpha = self.sample_time_s * self.gain_per_s / self.boundary
        self.error += self.sample_time_s * (
            disturbance - self.gain_per_s * _sat(injection_error / self.boundary)
        )
        return self.error


def simulate(observer: DiscreteSMO, disturbances: Iterable[float], **kwargs) -> List[float]:
    return [observer.step(d, **kwargs) for d in disturbances]
