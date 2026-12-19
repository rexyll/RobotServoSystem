"""Synthetic standard-DH serial robot pose-error propagation."""
from __future__ import annotations
from dataclasses import dataclass
import math
Matrix4=tuple[tuple[float,float,float,float],...]
@dataclass(frozen=True)
class DHJoint:
    link_a_mm:float
    link_alpha_rad:float
    link_d_mm:float
    zero_offset_rad:float
@dataclass(frozen=True)
class JointParameterError:
    delta_zero_offset_rad:float=0.0
    delta_link_a_mm:float=0.0
    delta_link_alpha_rad:float=0.0
    delta_link_d_mm:float=0.0
@dataclass(frozen=True)
class SerialRobotModel:
    robot_id:str
    calibration_revision:str
    joints:tuple[DHJoint,...]
    base_transform:Matrix4
    tool_transform:Matrix4
    max_position_error_mm:float|None=None
    max_orientation_error_rad:float|None=None
@dataclass(frozen=True)
class KinematicState:
    robot_id:str
    calibration_revision:str
    operation_epoch:str
    last_sample_window_id:str
    last_sequence:int
@dataclass(frozen=True)
class KinematicSample:
    robot_id:str
    calibration_revision:str
    operation_epoch:str
    sample_window_id:str
    sequence:int
    joint_positions_rad:tuple[float,...]
    parameter_errors:tuple[JointParameterError,...]
@dataclass(frozen=True)
class PoseErrorResult:
    accepted:bool
    status:str
    reason:str
    nominal_transform:Matrix4|None
    perturbed_transform:Matrix4|None
    exact_position_error_mm:tuple[float,float,float]|None
    exact_orientation_error_rad:tuple[float,float,float]|None
    linearized_position_error_mm:tuple[float,float,float]|None
    linearized_orientation_error_rad:tuple[float,float,float]|None
    position_linearization_residual_mm:tuple[float,float,float]|None
    orientation_linearization_residual_rad:tuple[float,float,float]|None
    parameter_jacobian:tuple[tuple[float,...],...]
    next_state:KinematicState|None
STEPS=(1e-6,1e-4,1e-6,1e-4)
def _finite(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def _eye():
    return ((1.,0.,0.,0.),(0.,1.,0.,0.),(0.,0.,1.,0.),(0.,0.,0.,1.))
def _mm(a,b):
    return tuple(tuple(sum(a[i][k]*b[k][j] for k in range(4)) for j in range(4)) for i in range(4))
def _dh(j,q):
    t=q+j.zero_offset_rad; c,s=math.cos(t),math.sin(t); ca,sa=math.cos(j.link_alpha_rad),math.sin(j.link_alpha_rad)
    return ((c,-s*ca,s*sa,j.link_a_mm*c),(s,c*ca,-c*sa,j.link_a_mm*s),(0.,sa,ca,j.link_d_mm),(0.,0.,0.,1.))
def _det(r):
    return r[0][0]*(r[1][1]*r[2][2]-r[1][2]*r[2][1])-r[0][1]*(r[1][0]*r[2][2]-r[1][2]*r[2][0])+r[0][2]*(r[1][0]*r[2][1]-r[1][1]*r[2][0])
def _valid_t(t):
    if not isinstance(t,tuple) or len(t)!=4 or any(not isinstance(row,tuple) or len(row)!=4 for row in t): return False
    if any(not _finite(x) for row in t for x in row): return False
    if any(abs(t[3][i]-(1. if i==3 else 0.))>1e-8 for i in range(4)): return False
    r=tuple(tuple(t[i][j] for j in range(3)) for i in range(3))
    for i in range(3):
        for j in range(3):
            if abs(sum(r[k][i]*r[k][j] for k in range(3))-(1. if i==j else 0.))>1e-6: return False
    return abs(_det(r)-1.)<=1e-6
def _validate(m):
    if not isinstance(m.robot_id,str) or not m.robot_id or not isinstance(m.calibration_revision,str) or not m.calibration_revision: return "missing_robot_identity"
    if not isinstance(m.joints,tuple) or not m.joints: return "missing_dh_joints"
    for j in m.joints:
        if not isinstance(j,DHJoint) or not all(_finite(x) for x in (j.link_a_mm,j.link_alpha_rad,j.link_d_mm,j.zero_offset_rad)): return "invalid_dh_parameter"
    if not _valid_t(m.base_transform) or not _valid_t(m.tool_transform): return "invalid_base_or_tool_transform"
    for name,v in (("position",m.max_position_error_mm),("orientation",m.max_orientation_error_rad)):
        if v is not None and (not _finite(v) or v<0): return "invalid_"+name+"_error_budget"
    return None
def _fk(m,q,joints):
    t=m.base_transform
    for j,angle in zip(joints,q): t=_mm(t,_dh(j,angle))
    return _mm(t,m.tool_transform)
def _rotlog(r):
    c=max(-1.,min(1.,(r[0][0]+r[1][1]+r[2][2]-1.)/2.)); a=math.acos(c)
    v=(r[2][1]-r[1][2],r[0][2]-r[2][0],r[1][0]-r[0][1])
    if a<1e-8: return tuple(.5*x for x in v)
    if abs(math.pi-a)<1e-6:
        axis=[math.sqrt(max(0.,(r[i][i]+1.)/2.)) for i in range(3)]
        if r[0][1]+r[1][0]<0: axis[1]*=-1
        if r[0][2]+r[2][0]<0: axis[2]*=-1
        n=math.sqrt(sum(x*x for x in axis))
        return tuple(math.pi*x/n for x in axis) if n>1e-12 else (math.pi,0.,0.)
    return tuple(a*x/(2.*math.sin(a)) for x in v)
def _rotrel(a,b):
    return tuple(tuple(sum(a[i][k]*b[j][k] for k in range(3)) for j in range(3)) for i in range(3))
def _pose_error(nom,actual):
    p=tuple(actual[i][3]-nom[i][3] for i in range(3))
    return p,_rotlog(_rotrel(actual,nom))
def _bad(reason):
    return PoseErrorResult(False,"INDETERMINATE",reason,None,None,None,None,None,None,None,None,(),None)
def _params(j):
    return [j.link_a_mm,j.link_alpha_rad,j.link_d_mm,j.zero_offset_rad]
def _replace_param(j,index,value):
    v=_params(j); v[index]=value; return DHJoint(*v)
def assess_pose_error(m,state,sample):
    reason=_validate(m)
    if reason: return _bad(reason)
    if not isinstance(state,KinematicState) or not state.operation_epoch or not state.last_sample_window_id or isinstance(state.last_sequence,bool) or not isinstance(state.last_sequence,int) or state.last_sequence<0: return _bad("invalid_state_continuity_metadata")
    if (state.robot_id,state.calibration_revision)!=(m.robot_id,m.calibration_revision) or (sample.robot_id,sample.calibration_revision)!=(m.robot_id,m.calibration_revision): return _bad("robot_identity_or_calibration_revision_mismatch")
    if not isinstance(sample.operation_epoch,str) or not sample.operation_epoch or sample.operation_epoch!=state.operation_epoch: return _bad("operation_epoch_mismatch")
    if not isinstance(sample.sample_window_id,str) or not sample.sample_window_id or sample.sample_window_id==state.last_sample_window_id: return _bad("missing_or_duplicate_sample_window")
    if isinstance(sample.sequence,bool) or not isinstance(sample.sequence,int) or sample.sequence!=state.last_sequence+1: return _bad("sequence_gap_or_regression")
    n=len(m.joints)
    if not isinstance(sample.joint_positions_rad,tuple) or len(sample.joint_positions_rad)!=n or any(not _finite(x) for x in sample.joint_positions_rad): return _bad("invalid_joint_position_vector")
    if not isinstance(sample.parameter_errors,tuple) or len(sample.parameter_errors)!=n or any(not isinstance(e,JointParameterError) or not all(_finite(x) for x in (e.delta_zero_offset_rad,e.delta_link_a_mm,e.delta_link_alpha_rad,e.delta_link_d_mm)) for e in sample.parameter_errors): return _bad("invalid_joint_parameter_error_vector")
    altered=[]
    for j,e in zip(m.joints,sample.parameter_errors):
        nj=DHJoint(j.link_a_mm+e.delta_link_a_mm,j.link_alpha_rad+e.delta_link_alpha_rad,j.link_d_mm+e.delta_link_d_mm,j.zero_offset_rad+e.delta_zero_offset_rad)
        if not all(_finite(x) for x in _params(nj)): return _bad("non_finite_perturbed_dh_parameter")
        altered.append(nj)
    q=sample.joint_positions_rad; nominal=_fk(m,q,m.joints); actual=_fk(m,q,tuple(altered))
    ep,er=_pose_error(nominal,actual)
    jac=[[] for _ in range(6)]
    # Parameter order per joint: zero offset, a, alpha, d.
    for ji in range(n):
        for pi,step in enumerate(STEPS):
            field=(3,0,1,2)[pi]; base=_params(m.joints[ji])[field]
            plus=list(m.joints); minus=list(m.joints)
            plus[ji]=_replace_param(m.joints[ji],field,base+step)
            minus[ji]=_replace_param(m.joints[ji],field,base-step)
            tp=_fk(m,q,tuple(plus)); tm=_fk(m,q,tuple(minus))
            pplus,_=_pose_error(nominal,tp); pminus,_=_pose_error(nominal,tm)
            for k in range(3): jac[k].append((pplus[k]-pminus[k])/(2.*step))
            dr=_rotlog(_rotrel(tp,tm))
            for k in range(3): jac[3+k].append(dr[k]/(2.*step))
    jmat=tuple(tuple(row) for row in jac)
    delta=tuple(v for e in sample.parameter_errors for v in (e.delta_zero_offset_rad,e.delta_link_a_mm,e.delta_link_alpha_rad,e.delta_link_d_mm))
    lin=tuple(sum(jmat[i][k]*delta[k] for k in range(len(delta))) for i in range(6))
    lp,lr=lin[:3],lin[3:]
    pr=tuple(ep[i]-lp[i] for i in range(3)); rr=tuple(er[i]-lr[i] for i in range(3))
    if any(not _finite(x) for row in jmat for x in row) or any(not _finite(x) for x in lin): return _bad("non_finite_parameter_jacobian_or_error")
    pn=math.sqrt(sum(x*x for x in ep)); rn=math.sqrt(sum(x*x for x in er))
    if m.max_position_error_mm is None and m.max_orientation_error_rad is None: status,why="BUDGET_NOT_CONFIGURED","pose_error_calculated_without_acceptance_budgets"
    elif ((m.max_position_error_mm is not None and pn>m.max_position_error_mm) or (m.max_orientation_error_rad is not None and rn>m.max_orientation_error_rad)): status,why="POSE_ERROR_BUDGET_EXCEEDED","one_or_more_declared_pose_error_budgets_exceeded"
    else: status,why="WITHIN_DECLARED_POSE_ERROR_BUDGET","declared_pose_error_budgets_not_exceeded"
    ns=KinematicState(m.robot_id,m.calibration_revision,state.operation_epoch,sample.sample_window_id,sample.sequence)
    return PoseErrorResult(True,status,why,nominal,actual,ep,er,lp,lr,pr,rr,jmat,ns)
def make_model(joints,**kw):
    d=dict(robot_id="serial-robot",calibration_revision="r1",joints=tuple(joints),base_transform=_eye(),tool_transform=_eye(),max_position_error_mm=.1,max_orientation_error_rad=1e-3); d.update(kw); return SerialRobotModel(**d)
def make_state(m,**kw):
    d=dict(operation_epoch="epoch-1",last_sample_window_id="window-0",last_sequence=0); d.update(kw); return KinematicState(m.robot_id,m.calibration_revision,d["operation_epoch"],d["last_sample_window_id"],d["last_sequence"])
def make_sample(m,**kw):
    n=len(m.joints); d=dict(robot_id=m.robot_id,calibration_revision=m.calibration_revision,operation_epoch="epoch-1",sample_window_id="window-1",sequence=1,joint_positions_rad=tuple(0. for _ in range(n)),parameter_errors=tuple(JointParameterError() for _ in range(n))); d.update(kw)
    return KinematicSample(d["robot_id"],d["calibration_revision"],d["operation_epoch"],d["sample_window_id"],d["sequence"],d["joint_positions_rad"],d["parameter_errors"])
