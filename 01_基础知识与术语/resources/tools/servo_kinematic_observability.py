"""Synthetic local observability and pose-set design for standard-DH serial robots."""
from __future__ import annotations
from dataclasses import dataclass
import math
from servo_serial_kinematic_error import assess_pose_error, make_sample, make_state

@dataclass(frozen=True)
class ObservabilityResult:
    accepted: bool
    status: str
    reason: str
    pose_count: int
    parameter_count: int
    rank: int
    singular_values: tuple[float,...]
    condition_number: float | None
    log_determinant_information: float | None
    next_state: object | None

@dataclass(frozen=True)
class PoseSelectionResult:
    accepted: bool
    status: str
    selected_indices: tuple[int,...]
    score: float
    reason: str

def _finite(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)

def _bad(reason):
    return ObservabilityResult(False,"INDETERMINATE",reason,0,0,0,(),None,None,None)

def _eigenvalues_symmetric(a):
    n=len(a)
    if n==0: return ()
    m=[list(row) for row in a]
    for _ in range(max(1,80*n*n)):
        p,q=0,0
        largest=0.0
        for i in range(n):
            for j in range(i+1,n):
                if abs(m[i][j])>largest:
                    largest=abs(m[i][j]); p,q=i,j
        if largest<1e-13: break
        tau=(m[q][q]-m[p][p])/(2.0*m[p][q])
        t=(1.0 if tau>=0 else -1.0)/(abs(tau)+math.sqrt(1.0+tau*tau))
        c=1.0/math.sqrt(1.0+t*t); s=t*c
        app,aqq,apq=m[p][p],m[q][q],m[p][q]
        m[p][p]=app-t*apq; m[q][q]=aqq+t*apq
        m[p][q]=m[q][p]=0.0
        for k in range(n):
            if k==p or k==q: continue
            mkp,mkq=m[k][p],m[k][q]
            m[k][p]=m[p][k]=c*mkp-s*mkq
            m[k][q]=m[q][k]=s*mkp+c*mkq
    return tuple(sorted((max(0.0,m[i][i]) for i in range(n)),reverse=True))

def _gram(rows,n):
    return tuple(tuple(sum(row[i]*row[j] for row in rows) for j in range(n)) for i in range(n))

def _logdet_spd(a):
    n=len(a); m=[list(row) for row in a]; total=0.0
    for i in range(n):
        pivot=m[i][i]
        for k in range(i):
            pivot-=m[i][k]*m[i][k]
        if pivot<=1e-15: return None
        diag=math.sqrt(pivot); total+=2.0*math.log(diag)
        for j in range(i+1,n):
            v=m[j][i]
            for k in range(i): v-=m[j][k]*m[i][k]
            m[j][i]=v/diag
    return total

def _scaled_rows(model, joint_poses, parameter_scales, measurement_sigmas):
    if not isinstance(joint_poses,tuple) or not joint_poses: return None,"missing_pose_set"
    n=len(model.joints); p=4*n
    if not isinstance(parameter_scales,tuple) or len(parameter_scales)!=p or any(not _finite(x) or x<=0 for x in parameter_scales): return None,"invalid_parameter_scales"
    if not isinstance(measurement_sigmas,tuple) or len(measurement_sigmas)!=6 or any(not _finite(x) or x<=0 for x in measurement_sigmas): return None,"invalid_measurement_sigmas"
    if any(not isinstance(q,tuple) or len(q)!=n or any(not _finite(x) for x in q) for q in joint_poses): return None,"invalid_joint_pose"
    state=make_state(model); rows=[]
    for i,q in enumerate(joint_poses):
        sample=make_sample(model,sample_window_id="observability-"+str(i+1),sequence=i+1,joint_positions_rad=q)
        result=assess_pose_error(model,state,sample)
        if not result.accepted: return None,"pose_jacobian_rejected:"+result.reason
        state=result.next_state
        for r in range(6):
            rows.append(tuple(result.parameter_jacobian[r][c]*parameter_scales[c]/measurement_sigmas[r] for c in range(p)))
    return (rows,state),None

def analyze_pose_set(model,joint_poses,parameter_scales,measurement_sigmas,rank_tolerance=1e-8):
    if not _finite(rank_tolerance) or rank_tolerance<=0 or rank_tolerance>=1: return _bad("invalid_rank_tolerance")
    built,reason=_scaled_rows(model,joint_poses,parameter_scales,measurement_sigmas)
    if reason: return _bad(reason)
    rows,state=built; p=4*len(model.joints)
    if any(not _finite(v) for row in rows for v in row): return _bad("non_finite_scaled_sensitivity")
    eig=_eigenvalues_symmetric(_gram(rows,p))
    singular=tuple(math.sqrt(v) for v in eig)
    largest=singular[0] if singular else 0.0
    threshold=largest*rank_tolerance
    rank=sum(1 for v in singular if v>threshold and v>0.0)
    full=rank==p
    cond=(largest/singular[-1]) if full and singular[-1]>0 else None
    logdet=(sum(math.log(v) for v in eig) if full else None)
    status="FULL_COLUMN_RANK" if full else "RANK_DEFICIENT"
    reason="local_scaled_sensitivity_has_full_column_rank" if full else "one_or_more_parameter_combinations_are_unobservable_or_below_rank_tolerance"
    return ObservabilityResult(True,status,reason,len(joint_poses),p,rank,singular,cond,logdet,state)

def select_pose_indices(model,candidate_joint_poses,selection_count,parameter_scales,measurement_sigmas):
    if not isinstance(candidate_joint_poses,tuple) or not candidate_joint_poses: return PoseSelectionResult(False,"INDETERMINATE",(),0.0,"missing_candidate_poses")
    if isinstance(selection_count,bool) or not isinstance(selection_count,int) or selection_count<1 or selection_count>len(candidate_joint_poses): return PoseSelectionResult(False,"INDETERMINATE",(),0.0,"invalid_selection_count")
    built,reason=_scaled_rows(model,candidate_joint_poses,parameter_scales,measurement_sigmas)
    if reason: return PoseSelectionResult(False,"INDETERMINATE",(),0.0,reason)
    rows,_=built; p=4*len(model.joints); blocks=[]
    for i in range(len(candidate_joint_poses)): blocks.append(rows[i*6:(i+1)*6])
    selected=[]; remaining=list(range(len(blocks))); score=0.0
    # Regularized D-optimal greedy heuristic: log det(I + J'J).
    for _ in range(selection_count):
        best=None; best_score=-math.inf
        for idx in remaining:
            trial=selected+[idx]; stacked=[r for j in trial for r in blocks[j]]
            g=_gram(stacked,p); regularized=tuple(tuple(g[i][j]+(1.0 if i==j else 0.0) for j in range(p)) for i in range(p))
            value=_logdet_spd(regularized)
            if value is not None and value>best_score:
                best,best_score=idx,value
        if best is None: return PoseSelectionResult(False,"INDETERMINATE",tuple(selected),score,"regularized_information_matrix_not_positive_definite")
        selected.append(best); remaining.remove(best); score=best_score
    return PoseSelectionResult(True,"HEURISTIC_SELECTION",tuple(selected),score,"greedy_regularized_d_optimal_design_not_a_global_optimum")
