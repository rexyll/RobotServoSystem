"""PMSM dq current-model discretization reference.

Standard-library only. This is an offline reference, not production firmware.
Assumptions: rotor-flux-oriented dq convention as documented in study 56.124;
parameters and electrical speed are frozen over one sample.
"""
from dataclasses import dataclass
from math import isfinite
from typing import Tuple

Vec2 = Tuple[float, float]
Mat2 = Tuple[Tuple[float, float], Tuple[float, float]]


def _check_positive(name: str, value: float) -> None:
    if not isfinite(value) or value <= 0.0:
        raise ValueError(f"{name} must be finite and > 0")


def mat_vec(a: Mat2, x: Vec2) -> Vec2:
    return (a[0][0] * x[0] + a[0][1] * x[1],
            a[1][0] * x[0] + a[1][1] * x[1])


def mat_add(a: Mat2, b: Mat2) -> Mat2:
    return ((a[0][0] + b[0][0], a[0][1] + b[0][1]),
            (a[1][0] + b[1][0], a[1][1] + b[1][1]))


def mat_scale(a: Mat2, k: float) -> Mat2:
    return ((a[0][0] * k, a[0][1] * k),
            (a[1][0] * k, a[1][1] * k))


def mat_inverse(a: Mat2) -> Mat2:
    det = a[0][0] * a[1][1] - a[0][1] * a[1][0]
    if not isfinite(det) or abs(det) < 1e-15:
        raise ValueError("singular or ill-conditioned 2x2 matrix")
    return ((a[1][1] / det, -a[0][1] / det),
            (-a[1][0] / det, a[0][0] / det))


@dataclass(frozen=True)
class PMSMParameters:
    rs_ohm: float
    ld_h: float
    lq_h: float
    psi_f_wb: float

    def validate(self):
        _check_positive("rs_ohm", self.rs_ohm)
        _check_positive("ld_h", self.ld_h)
        _check_positive("lq_h", self.lq_h)
        if not isfinite(self.psi_f_wb) or self.psi_f_wb < 0.0:
            raise ValueError("psi_f_wb must be finite and >= 0")


@dataclass(frozen=True)
class ContinuousDQModel:
    a: Mat2
    b: Mat2
    c: Vec2  # constant term for frozen electrical speed


@dataclass(frozen=True)
class DiscreteDQModel:
    ad: Mat2
    bd: Mat2
    cd: Vec2


def build_dq_model(p: PMSMParameters, omega_e_rad_s: float) -> ContinuousDQModel:
    p.validate()
    if not isfinite(omega_e_rad_s):
        raise ValueError("omega_e_rad_s must be finite")
    a = ((-p.rs_ohm / p.ld_h, omega_e_rad_s * p.lq_h / p.ld_h),
         (-omega_e_rad_s * p.ld_h / p.lq_h, -p.rs_ohm / p.lq_h))
    b = ((1.0 / p.ld_h, 0.0), (0.0, 1.0 / p.lq_h))
    c = (0.0, -omega_e_rad_s * p.psi_f_wb / p.lq_h)
    return ContinuousDQModel(a, b, c)


def discretize_euler(model: ContinuousDQModel, ts_s: float) -> DiscreteDQModel:
    _check_positive("ts_s", ts_s)
    ad = mat_add(((1.0, 0.0), (0.0, 1.0)), mat_scale(model.a, ts_s))
    bd = mat_scale(model.b, ts_s)
    cd = (model.c[0] * ts_s, model.c[1] * ts_s)
    return DiscreteDQModel(ad, bd, cd)


def discretize_tustin(model: ContinuousDQModel, ts_s: float) -> DiscreteDQModel:
    _check_positive("ts_s", ts_s)
    half_at = mat_scale(model.a, ts_s / 2.0)
    left = mat_add(((1.0, 0.0), (0.0, 1.0)),
                   ((-half_at[0][0], -half_at[0][1]),
                    (-half_at[1][0], -half_at[1][1])))
    right = mat_add(((1.0, 0.0), (0.0, 1.0)), half_at)
    inv_left = mat_inverse(left)
    ad = ((inv_left[0][0] * right[0][0] + inv_left[0][1] * right[1][0],
           inv_left[0][0] * right[0][1] + inv_left[0][1] * right[1][1]),
          (inv_left[1][0] * right[0][0] + inv_left[1][1] * right[1][0],
           inv_left[1][0] * right[0][1] + inv_left[1][1] * right[1][1]))
    bd_base = mat_scale(model.b, ts_s)
    bd = ((inv_left[0][0] * bd_base[0][0] + inv_left[0][1] * bd_base[1][0],
           inv_left[0][0] * bd_base[0][1] + inv_left[0][1] * bd_base[1][1]),
          (inv_left[1][0] * bd_base[0][0] + inv_left[1][1] * bd_base[1][0],
           inv_left[1][0] * bd_base[0][1] + inv_left[1][1] * bd_base[1][1]))
    c_base = (model.c[0] * ts_s, model.c[1] * ts_s)
    cd = (inv_left[0][0] * c_base[0] + inv_left[0][1] * c_base[1],
          inv_left[1][0] * c_base[0] + inv_left[1][1] * c_base[1])
    return DiscreteDQModel(ad, bd, cd)


def predict(model: DiscreteDQModel, state: Vec2, voltage_dq: Vec2) -> Vec2:
    ax = mat_vec(model.ad, state)
    bu = mat_vec(model.bd, voltage_dq)
    result = (ax[0] + bu[0] + model.cd[0],
              ax[1] + bu[1] + model.cd[1])
    if not all(isfinite(x) for x in result):
        raise FloatingPointError("non-finite observer prediction")
    return result


def innovation(measured_dq: Vec2, predicted_dq: Vec2) -> Vec2:
    return (measured_dq[0] - predicted_dq[0],
            measured_dq[1] - predicted_dq[1])
