"""Offline interval compatibility model for dual-encoder drivetrain mechanics."""
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class Assessment:
    accepted: bool
    status: str
    reason: str
    residual_min: float
    residual_max: float
    elastic_min: float
    elastic_max: float
    backlash_min: float
    backlash_max: float
    expected_min: float
    expected_max: float
    overlap_min: float
    overlap_max: float
    source_selection_performed: bool = False
    feedback_switch_recommended: bool = False

def _finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

def _invalid(reason):
    return Assessment(False, "INDETERMINATE", reason, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)

def assess(residual, residual_error, torque_min, torque_max, stiffness_min,
           stiffness_max, backlash_min, backlash_max, engaged_direction,
           max_residual_error):
    """Residual is load angle minus motor-derived load angle; all angles rad, torque Nm."""
    values = ((residual,"residual"),(residual_error,"residual_error"),
      (torque_min,"torque_min"),(torque_max,"torque_max"),
      (stiffness_min,"stiffness_min"),(stiffness_max,"stiffness_max"),
      (backlash_min,"backlash_min"),(backlash_max,"backlash_max"),
      (max_residual_error,"max_residual_error"))
    for value, name in values:
        if not _finite(value):
            return _invalid("invalid_" + name)
    if residual_error < 0 or max_residual_error < 0:
        return _invalid("negative_uncertainty")
    if torque_min > torque_max:
        return _invalid("reversed_torque_interval")
    if stiffness_min <= 0 or stiffness_min > stiffness_max:
        return _invalid("invalid_stiffness_interval")
    if backlash_min < 0 or backlash_min > backlash_max:
        return _invalid("invalid_backlash_interval")
    if isinstance(engaged_direction, bool) or engaged_direction not in (-1,0,1):
        return _invalid("invalid_engaged_direction")
    elastic = [t/k for t in (float(torque_min),float(torque_max))
               for k in (float(stiffness_min),float(stiffness_max))]
    emin, emax = min(elastic), max(elastic)
    if engaged_direction == 1:
        bmin,bmax = float(backlash_min),float(backlash_max)
    elif engaged_direction == -1:
        bmin,bmax = -float(backlash_max),-float(backlash_min)
    else:
        bmin,bmax = -float(backlash_max),float(backlash_max)
    expected_min, expected_max = emin+bmin, emax+bmax
    rmin,rmax = float(residual)-float(residual_error),float(residual)+float(residual_error)
    if not all(math.isfinite(v) for v in (expected_min,expected_max,rmin,rmax)):
        return _invalid("interval_overflow")
    omin,omax = max(rmin,expected_min),min(rmax,expected_max)
    common=(rmin,rmax,emin,emax,bmin,bmax,expected_min,expected_max,omin,omax)
    if residual_error > max_residual_error:
        return Assessment(False,"INDETERMINATE","residual_uncertainty_budget_exceeded",*common)
    if omin > omax:
        return Assessment(False,"OUTSIDE_DECLARED_MECHANICAL_MODEL",
          "observed_residual_interval_disjoint",*common)
    return Assessment(True,"COMPATIBLE_WITH_DECLARED_MECHANICAL_MODEL",
      "observed_residual_interval_intersects",*common)
