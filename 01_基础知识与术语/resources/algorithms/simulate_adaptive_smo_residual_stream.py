"""Reproduce the synthetic residual-stream example documented in study 56.127."""
import random

from adaptive_smo_diagnostic_reference import (
    ResidualMonitor, ThresholdConfig, evaluate_detection,
)


def main():
    rng = random.Random(127)
    healthy_baseline = [rng.gauss(0.0, 0.006) for _ in range(500)]
    monitor = ResidualMonitor(
        healthy_baseline,
        ThresholdConfig(
            sigma_multiplier=5.0,
            threshold_floor=0.03,
            confirm_count=4,
            recovery_count=10,
        ),
    )

    residuals = [rng.gauss(0.0, 0.006) for _ in range(200)]
    fault_flags = [False] * 200
    for index in range(100):
        residuals.append(rng.gauss(0.0005 * index, 0.006))
        fault_flags.append(index >= 60)

    states = [monitor.update(value) for value in residuals]
    metrics = evaluate_detection(states, fault_flags)
    print(f"baseline_center={monitor.center:.9f}")
    print(f"baseline_scale={monitor.scale:.9f}")
    print(f"threshold={monitor.threshold:.9f}")
    print(metrics)


if __name__ == "__main__":
    main()
