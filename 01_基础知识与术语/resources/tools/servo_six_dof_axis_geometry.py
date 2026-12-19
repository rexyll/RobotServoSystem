"""Synthetic six-DOF linear-axis error and multi-axis geometry model.

This is a first-order rigid-body error model. It does not model flexible
deformation, nonlinear guideway contact, thermal drift, servo dynamics,
or a complete machine-tool volumetric error map.
"""
from __future__ import annotations
from dataclasses import dataclass
import math

Vector = tuple[float, float, float]

@dataclass(frozen=True)
class AxisErrorMotion:
    positioning_mm: float
    straightness_u_mm: float
    straightness_v_mm: float
    roll_rad: float
    pitch_rad: float
    yaw_rad: float

@dataclass(frozen=True)
class AxisContribution:
    axis_id: str
    commanded_travel_mm: float
    direction: Vector
    transverse_u: Vector
    transverse_v: Vector
    error_motion: AxisErrorMotion
    functional_point_lever_arm_mm: Vector
    frame_orientation_error_rad: Vector = (0.0, 0.0, 0.0)

@dataclass(frozen=True)
class AxisPairSquareness:
    axis_a: str
    axis_b: str
    nominal_angle_rad: float = math.pi / 2.0

@dataclass(frozen=True)
class GeometryConfig:
    geometry_id: str
    calibration_revision: str
    max_position_error_mm: float | None = None
    max_squareness_error_rad: float | None = None

@dataclass(frozen=True)
class GeometryState:
    geometry_id: str
    calibration_revision: str
    operation_epoch: str
    last_sample_window_id: str
    last_sequence: int

@dataclass(frozen=True)
class GeometrySample:
    geometry_id: str
    calibration_revision: str
    operation_epoch: str
    sample_window_id: str
    sequence: int
    axes: tuple[AxisContribution, ...]
    squareness_pairs: tuple[AxisPairSquareness, ...] = ()

@dataclass(frozen=True)
class AxisErrorResult:
    axis_id: str
    positioning_vector_mm: Vector
    straightness_vector_mm: Vector
    angular_lever_arm_vector_mm: Vector
    frame_orientation_vector_mm: Vector
    total_error_vector_mm: Vector

@dataclass(frozen=True)
class SquarenessResult:
    axis_a: str
    axis_b: str
    measured_angle_rad: float
    nominal_angle_rad: float
    error_rad: float

@dataclass(frozen=True)
class GeometryAssessment:
    accepted: bool
    status: str
    reason: str
    nominal_position_mm: Vector | None
    total_error_vector_mm: Vector | None
    actual_position_mm: Vector | None
    axis_results: tuple[AxisErrorResult, ...]
    squareness_results: tuple[SquarenessResult, ...]
    conservative_translation_bound_mm: float | None
    next_state: GeometryState | None

def _finite(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

def _vec(v: object) -> bool:
    return isinstance(v, tuple) and len(v) == 3 and all(_finite(x) for x in v)

def _add(a: Vector, b: Vector) -> Vector:
    return (a[0]+b[0], a[1]+b[1], a[2]+b[2])

def _scale(s: float, v: Vector) -> Vector:
    return (s*v[0], s*v[1], s*v[2])

def _dot(a: Vector, b: Vector) -> float:
    return sum(x*y for x,y in zip(a,b))

def _cross(a: Vector, b: Vector) -> Vector:
    return (a[1]*b[2]-a[2]*b[1],
            a[2]*b[0]-a[0]*b[2],
            a[0]*b[1]-a[1]*b[0])

def _norm(a: Vector) -> float:
    return math.sqrt(_dot(a,a))

def _unit(v: Vector) -> bool:
    return abs(_norm(v)-1.0) <= 1e-6

def _orthogonal(a: Vector, b: Vector) -> bool:
    return abs(_dot(a,b)) <= 1e-6

def validate_config(c: GeometryConfig) -> tuple[bool,str]:
    if not isinstance(c.geometry_id,str) or not c.geometry_id or not isinstance(c.calibration_revision,str) or not c.calibration_revision:
        return False,"missing_geometry_identity"
    for name,value in (("position",c.max_position_error_mm),("squareness",c.max_squareness_error_rad)):
        if value is not None and (not _finite(value) or value < 0):
            return False,"invalid_"+name+"_error_budget"
    return True,"geometry_config_valid"

def initialize_state(c: GeometryConfig, *, operation_epoch: str, last_sample_window_id: str, last_sequence: int=0):
    ok,reason=validate_config(c)
    if not ok: return False,reason,None
    if not isinstance(operation_epoch,str) or not operation_epoch or not isinstance(last_sample_window_id,str) or not last_sample_window_id:
        return False,"missing_state_continuity_identity",None
    if isinstance(last_sequence,bool) or not isinstance(last_sequence,int) or last_sequence<0:
        return False,"invalid_state_sequence",None
    return True,"geometry_state_initialized",GeometryState(c.geometry_id,c.calibration_revision,operation_epoch,last_sample_window_id,last_sequence)

def _invalid(reason: str) -> GeometryAssessment:
    return GeometryAssessment(False,"INDETERMINATE",reason,None,None,None,(),(),None,None)

def _validate_axis(a: AxisContribution) -> str | None:
    if not isinstance(a.axis_id,str) or not a.axis_id: return "missing_axis_id"
    if not _finite(a.commanded_travel_mm): return "invalid_axis_travel"
    if not _vec(a.direction) or not _vec(a.transverse_u) or not _vec(a.transverse_v) or not _vec(a.functional_point_lever_arm_mm) or not _vec(a.frame_orientation_error_rad):
        return "invalid_axis_vector"
    if not _unit(a.direction) or not _unit(a.transverse_u) or not _unit(a.transverse_v):
        return "axis_basis_vectors_must_be_unit"
    if not _orthogonal(a.direction,a.transverse_u) or not _orthogonal(a.direction,a.transverse_v) or not _orthogonal(a.transverse_u,a.transverse_v):
        return "axis_basis_vectors_must_be_orthogonal"
    e=a.error_motion
    values=(e.positioning_mm,e.straightness_u_mm,e.straightness_v_mm,e.roll_rad,e.pitch_rad,e.yaw_rad)
    if any(not _finite(x) for x in values): return "invalid_six_dof_error_motion"
    if any(abs(x)>=math.pi/2 for x in (e.roll_rad,e.pitch_rad,e.yaw_rad)): return "angular_error_outside_model_domain"
    return None

def assess_geometry(c: GeometryConfig, state: GeometryState, sample: GeometrySample) -> GeometryAssessment:
    ok,reason=validate_config(c)
    if not ok: return _invalid(reason)
    if not isinstance(state.operation_epoch,str) or not state.operation_epoch or not isinstance(state.last_sample_window_id,str) or not state.last_sample_window_id or isinstance(state.last_sequence,bool) or not isinstance(state.last_sequence,int) or state.last_sequence<0:
        return _invalid("invalid_state_continuity_metadata")
    ident=(c.geometry_id,c.calibration_revision)
    if (state.geometry_id,state.calibration_revision)!=ident or (sample.geometry_id,sample.calibration_revision)!=ident:
        return _invalid("geometry_identity_mismatch")
    if not isinstance(sample.operation_epoch,str) or not sample.operation_epoch or sample.operation_epoch!=state.operation_epoch:
        return _invalid("operation_epoch_mismatch")
    if not isinstance(sample.sample_window_id,str) or not sample.sample_window_id or sample.sample_window_id==state.last_sample_window_id:
        return _invalid("missing_or_duplicate_sample_window")
    if isinstance(sample.sequence,bool) or not isinstance(sample.sequence,int) or sample.sequence!=state.last_sequence+1:
        return _invalid("sequence_gap_or_regression")
    if not isinstance(sample.axes,tuple) or not sample.axes:
        return _invalid("missing_axis_contributions")
    ids=[a.axis_id for a in sample.axes]
    if len(set(ids))!=len(ids): return _invalid("duplicate_axis_id")
    for a in sample.axes:
        err=_validate_axis(a)
        if err: return _invalid(err)
    axis_map={a.axis_id:a for a in sample.axes}
    nominal=(0.0,0.0,0.0)
    total=(0.0,0.0,0.0)
    results=[]
    conservative=0.0
    for a in sample.axes:
        nominal_part=_scale(a.commanded_travel_mm,a.direction)
        nominal=_add(nominal,nominal_part)
        e=a.error_motion
        positioning=_scale(e.positioning_mm,a.direction)
        straight=_add(_scale(e.straightness_u_mm,a.transverse_u),_scale(e.straightness_v_mm,a.transverse_v))
        omega=(e.roll_rad,e.pitch_rad,e.yaw_rad)
        angular=_cross(omega,a.functional_point_lever_arm_mm)
        frame=_cross(a.frame_orientation_error_rad,nominal_part)
        err=_add(_add(positioning,straight),_add(angular,frame))
        if any(not math.isfinite(x) for x in err): return _invalid("non_finite_axis_error_result")
        total=_add(total,err)
        conservative += _norm(positioning)+_norm(straight)+_norm(angular)+_norm(frame)
        results.append(AxisErrorResult(a.axis_id,positioning,straight,angular,frame,err))
    sq=[]
    for pair in sample.squareness_pairs:
        if pair.axis_a not in axis_map or pair.axis_b not in axis_map or pair.axis_a==pair.axis_b:
            return _invalid("squareness_pair_axis_reference_invalid")
        if not _finite(pair.nominal_angle_rad) or not 0.0<pair.nominal_angle_rad<math.pi:
            return _invalid("invalid_nominal_squareness_angle")
        a,b=axis_map[pair.axis_a],axis_map[pair.axis_b]
        measured=math.acos(max(-1.0,min(1.0,_dot(a.direction,b.direction))))
        sq.append(SquarenessResult(pair.axis_a,pair.axis_b,measured,pair.nominal_angle_rad,measured-pair.nominal_angle_rad))
    if not _finite(conservative) or any(not math.isfinite(x) for x in total):
        return _invalid("non_finite_geometry_aggregate")
    actual=_add(nominal,total)
    pos_exceeded=c.max_position_error_mm is not None and conservative>c.max_position_error_mm
    sq_exceeded=c.max_squareness_error_rad is not None and any(abs(x.error_rad)>c.max_squareness_error_rad for x in sq)
    if c.max_position_error_mm is None and c.max_squareness_error_rad is None:
        status,reason="BUDGET_NOT_CONFIGURED","geometry_calculated_without_acceptance_budgets"
    elif pos_exceeded or sq_exceeded:
        status,reason="GEOMETRY_BUDGET_EXCEEDED","one_or_more_declared_geometry_budgets_exceeded"
    else:
        status,reason="WITHIN_DECLARED_GEOMETRY_BUDGET","declared_geometry_budgets_not_exceeded_by_modeled_terms"
    ns=GeometryState(c.geometry_id,c.calibration_revision,state.operation_epoch,sample.sample_window_id,sample.sequence)
    return GeometryAssessment(True,status,reason,nominal,total,actual,tuple(results),tuple(sq),conservative,ns)

def make_axis(axis_id: str, direction: Vector, transverse_u: Vector, transverse_v: Vector, **kw) -> AxisContribution:
    d=dict(commanded_travel_mm=0.0,error_motion=AxisErrorMotion(0,0,0,0,0,0),functional_point_lever_arm_mm=(0,0,0),frame_orientation_error_rad=(0,0,0))
    d.update(kw)
    return AxisContribution(axis_id,d["commanded_travel_mm"],direction,transverse_u,transverse_v,d["error_motion"],d["functional_point_lever_arm_mm"],d["frame_orientation_error_rad"])

def make_config(**kw):
    d=dict(geometry_id="robot-geometry",calibration_revision="r1",max_position_error_mm=0.1,max_squareness_error_rad=1e-4)
    d.update(kw)
    return GeometryConfig(**d)

def make_state(c,**kw):
    d=dict(operation_epoch="epoch-1",last_sample_window_id="window-0",last_sequence=0)
    d.update(kw)
    ok,reason,state=initialize_state(c,**d)
    if not ok: raise ValueError(reason)
    return state

def make_sample(c,**kw):
    d=dict(operation_epoch="epoch-1",sample_window_id="window-1",sequence=1,axes=())
    d.update(kw)
    return GeometrySample(c.geometry_id,c.calibration_revision,d["operation_epoch"],d["sample_window_id"],d["sequence"],d["axes"],d.get("squareness_pairs",()))
