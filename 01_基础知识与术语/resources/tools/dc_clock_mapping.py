#!/usr/bin/env python3
"""Offline reference estimator for IgH DC low-32-bit clock samples.

CSV columns:
  mono_before_ns,mono_after_ns,dc_low32_ns

This tool demonstrates wrap-safe sample unwrapping and centered affine fitting.
It is not a real-time clock servo and does not access EtherCAT hardware.
"""
from __future__ import annotations

import argparse
import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

WRAP = 1 << 32
HALF_WRAP = 1 << 31


@dataclass(frozen=True)
class Sample:
    mono_before_ns: int
    mono_after_ns: int
    dc_low32_ns: int

    @property
    def midpoint_ns(self) -> int:
        return self.mono_before_ns + (self.mono_after_ns - self.mono_before_ns) // 2

    @property
    def bracket_half_width_ns(self) -> int:
        return (self.mono_after_ns - self.mono_before_ns + 1) // 2


@dataclass(frozen=True)
class Fit:
    slope: float
    intercept_ns: float
    frequency_error_ppb: float
    rms_residual_ns: float
    max_abs_residual_ns: float
    sample_count: int


def unwrap(samples: Iterable[Sample], max_interval_ns: int) -> list[tuple[int, int, int]]:
    """Return (mono midpoint, unwrapped DC ns, bracket half-width).

    The caller must provide a conservative max sample interval below HALF_WRAP.
    A modular delta is accepted only when the observed monotonic interval is
    positive, no greater than max_interval_ns, and below HALF_WRAP.
    """
    if not 0 < max_interval_ns < HALF_WRAP:
        raise ValueError("max_interval_ns must be in (0, 2^31 ns)")
    result: list[tuple[int, int, int]] = []
    prev: Sample | None = None
    dc_unwrapped = 0

    for s in samples:
        if s.mono_after_ns <= s.mono_before_ns:
            raise ValueError("invalid monotonic bracket")
        if not 0 <= s.dc_low32_ns < WRAP:
            raise ValueError("dc_low32_ns must be uint32")
        if prev is None:
            dc_unwrapped = s.dc_low32_ns
        else:
            elapsed = s.midpoint_ns - prev.midpoint_ns
            if elapsed <= 0 or elapsed > max_interval_ns or elapsed >= HALF_WRAP:
                raise ValueError("ambiguous or invalid sample interval; reacquire mapping")
            delta = (s.dc_low32_ns - prev.dc_low32_ns) & 0xFFFFFFFF
            # This guard detects gross discontinuities, but cannot prove that a
            # device reset did not coincidentally produce a plausible delta.
            if delta >= HALF_WRAP:
                raise ValueError("ambiguous backward/large modular delta")
            dc_unwrapped += delta
        result.append((s.midpoint_ns, dc_unwrapped, s.bracket_half_width_ns))
        prev = s
    return result


def fit_affine(points: list[tuple[int, int, int]]) -> Fit:
    if len(points) < 3:
        raise ValueError("at least three accepted samples are required")
    m0 = points[0][0]
    d0 = points[0][1]
    xs = [float(m - m0) for m, _, _ in points]
    ys = [float(d - d0) for _, d, _ in points]
    xbar = sum(xs) / len(xs)
    ybar = sum(ys) / len(ys)
    denom = sum((x - xbar) ** 2 for x in xs)
    if denom == 0:
        raise ValueError("monotonic samples have no time span")
    slope = sum((x - xbar) * (y - ybar) for x, y in zip(xs, ys)) / denom
    centered_intercept = ybar - slope * xbar
    intercept = float(d0) + centered_intercept - slope * float(m0)
    residuals = [y - (slope * x + centered_intercept) for x, y in zip(xs, ys)]
    rms = math.sqrt(sum(r * r for r in residuals) / len(residuals))
    return Fit(
        slope=slope,
        intercept_ns=intercept,
        frequency_error_ppb=(slope - 1.0) * 1e9,
        rms_residual_ns=rms,
        max_abs_residual_ns=max(abs(r) for r in residuals),
        sample_count=len(points),
    )


def load_samples(path: Path) -> list[Sample]:
    with path.open(newline="", encoding="utf-8") as f:
        rows = csv.DictReader(f)
        return [
            Sample(
                int(row["mono_before_ns"]),
                int(row["mono_after_ns"]),
                int(row["dc_low32_ns"]),
            )
            for row in rows
        ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--max-interval-ns", type=int, required=True,
                        help="validated maximum sample interval, strictly < 2^31")
    args = parser.parse_args()
    points = unwrap(load_samples(args.csv), args.max_interval_ns)
    fit = fit_affine(points)
    print(f"samples={fit.sample_count}")
    print(f"slope={fit.slope:.12f}")
    print(f"frequency_error_ppb={fit.frequency_error_ppb:.3f}")
    print(f"intercept_ns={fit.intercept_ns:.3f}")
    print(f"rms_residual_ns={fit.rms_residual_ns:.3f}")
    print(f"max_abs_residual_ns={fit.max_abs_residual_ns:.3f}")
    print("NOTE: residual excludes unmodeled EtherCAT path-delay uncertainty.")


if __name__ == "__main__":
    main()
