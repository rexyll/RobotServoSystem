"""Synthetic base/tool-frame and standard-DH parameter coupling analysis."""
from __future__ import annotations
from dataclasses import dataclass
import math
from servo_serial_kinematic_error import assess_pose_error, make_sample, make_state, _fk, _pose_error, _mm

@dataclass(frozen=True)
class CouplingPair:
    first_parameter: str
    second_parameter: str
    absolute_cosine: float

@dataclass(frozen=True)
class FrameCouplingResult:
    accepted: bool
    status: str
    reason: str
    pose_count: int
    parameter_count: int
    rank: int
    singular_values: tuple[float,...]
    highly_coupled_pairs: tuple[CouplingPair,...]
    parameter_names: tuple[str,...]
    next_state: object | None

def _finite(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)

def _bad(reason):
    return FrameCouplingResult(False,"INDETERMINATE",reason,0,0,0,(),(),(),None)

def _rotvec(v):
    x,y,z=v; a=math.sqrt(x*x+y*y+z*z)
    if a<1e-15: return ((1.,0.,0.),(0.,1.,0.),(0.,0.,1.))
    k=((0.,-z,y),(z,0.,-x),(-y,x,0.))
    k2=tuple(tuple(sum(k[i][m]*k[m][j] for m in range(3)) for j in range(3)) for i in range(3))
    s=math.sin(a)/a; c=(1.-math.cos(a))/(a*a)
    return tuple(tuple((1. if i==j else 0.)+s*k[i][j]+c*k2[i][j] for j in range(3)) for i in range(3))

def _delta6(v):
    r=_rotvec(v[3:])
    return tuple(tuple(r[i][j] if j<3 else v[i] for j in range(4)) for i in range(3))+((0.,0.,0.,1.),)

def _compose_delta(t,v,left):
    d=_delta6(v)
    return _mm(d,t) if left else _mm(t,d)

def _gram(rows,n):
    return tuple(tuple(sum(row[i]*row[j] for row in rows) for j in range(n)) for i in range(n))

def _eigenvalues_symmetric(a):
    n=len(a); m=[list(row) for row in a]
    for _ in range(max(1,100*n*n)):
        p=q=0; largest=0.0
        for i in range(n):
            for j in range(i+1,n):
                if abs(m[i][j])>largest: largest=abs(m[i][j]); p,q=i,j
        if largest<1e-12: break
        tau=(m[q][q]-m[p][p])/(2*m[p][q])
        t=(1. if tau>=0 else -1.)/(abs(tau)+math.sqrt(1+tau*tau))
        c=1/math.sqrt(1+t*t); s=t*c
        app,aqq,apq=m[p][p],m[q][q],m[p][q]
        m[p][p]=app-t*apq; m[q][q]=aqq+t*apq; m[p][q]=m[q][p]=0.
        for k in range(n):
            if k in (p,q): continue
            x,y=m[k][p],m[k][q]
            m[k][p]=m[p][k]=c*x-s*y; m[k][q]=m[q][k]=s*x+c*y
    return tuple(sorted((max(0.,m[i][i]) for i in range(n)),reverse=True))

def _pose_vector(nom,actual):
    p,r=_pose_error(nom,actual)
    return p+r

def _external_column(model,q,nominal,which,index):
    step=1e-4 if index<3 else 1e-6
    vp=[0.]*6; vm=[0.]*6; vp[index]=step; vm[index]=-step
    if which=="base":
        bp=_compose_delta(model.base_transform,vp,True); bm=_compose_delta(model.base_transform,vm,True)
        mp=model.__class__(**{**model.__dict__,"base_transform":bp})
        mn=model.__class__(**{**model.__dict__,"base_transform":bm})
    else:
        tp=_compose_delta(model.tool_transform,vp,False); tm=_compose_delta(model.tool_transform,vm,False)
        mp=model.__class__(**{**model.__dict__,"tool_transform":tp})
        mn=model.__class__(**{**model.__dict__,"tool_transform":tm})
    plus=_pose_vector(nominal,_fk(mp,q,mp.joints)); minus=_pose_vector(nominal,_fk(mn,q,mn.joints))
    return tuple((plus[k]-minus[k])/(2.*step) for k in range(6))

def analyze_frame_parameter_coupling(model,joint_poses,parameter_scales,measurement_sigmas,correlation_threshold=0.98,rank_tolerance=1e-8):
    if not isinstance(joint_poses,tuple) or not joint_poses: return _bad("missing_pose_set")
    n=len(model.joints); dh_count=4*n; p=12+dh_count
    if not isinstance(parameter_scales,tuple) or len(parameter_scales)!=p or any(not _finite(x) or x<=0 for x in parameter_scales): return _bad("invalid_parameter_scales")
    if not isinstance(measurement_sigmas,tuple) or len(measurement_sigmas)!=6 or any(not _finite(x) or x<=0 for x in measurement_sigmas): return _bad("invalid_measurement_sigmas")
    if not _finite(correlation_threshold) or correlation_threshold<=0 or correlation_threshold>1: return _bad("invalid_correlation_threshold")
    if not _finite(rank_tolerance) or rank_tolerance<=0 or rank_tolerance>=1: return _bad("invalid_rank_tolerance")
    if any(not isinstance(q,tuple) or len(q)!=n or any(not _finite(x) for x in q) for q in joint_poses): return _bad("invalid_joint_pose")
    names=tuple("base."+x for x in ("tx","ty","tz","rx","ry","rz"))+tuple("joint"+str(i+1)+"."+x for i in range(n) for x in ("zero","a","alpha","d"))+tuple("tool."+x for x in ("tx","ty","tz","rx","ry","rz"))
    state=make_state(model); rows=[]
    for i,q in enumerate(joint_poses):
        sample=make_sample(model,sample_window_id="frame-coupling-"+str(i+1),sequence=i+1,joint_positions_rad=q)
        result=assess_pose_error(model,state,sample)
        if not result.accepted: return _bad("pose_jacobian_rejected:"+result.reason)
        state=result.next_state
        nominal=result.nominal_transform
        base_cols=tuple(_external_column(model,q,nominal,"base",k) for k in range(6))
        tool_cols=tuple(_external_column(model,q,nominal,"tool",k) for k in range(6))
        dh_cols=tuple(tuple(result.parameter_jacobian[r][c] for r in range(6)) for c in range(dh_count))
        cols=base_cols+dh_cols+tool_cols
        for r in range(6):
            rows.append(tuple(cols[c][r]*parameter_scales[c]/measurement_sigmas[r] for c in range(p)))
    if any(not _finite(v) for row in rows for v in row): return _bad("non_finite_augmented_jacobian")
    eig=_eigenvalues_symmetric(_gram(rows,p))
    singular=tuple(math.sqrt(v) for v in eig); largest=singular[0] if singular else 0.
    rank=sum(1 for v in singular if largest>0 and v>largest*rank_tolerance)
    cols=tuple(tuple(row[j] for row in rows) for j in range(p)); pairs=[]
    for i in range(p):
        for j in range(i+1,p):
            cross_frame_dh=((i<6 and 6<=j<6+dh_count) or (6<=i<6+dh_count and j>=6+dh_count) or (i<6 and j>=6+dh_count))
            if not cross_frame_dh: continue
            ni=math.sqrt(sum(x*x for x in cols[i])); nj=math.sqrt(sum(x*x for x in cols[j]))
            if ni<=1e-15 or nj<=1e-15: continue
            cosine=abs(sum(a*b for a,b in zip(cols[i],cols[j]))/(ni*nj))
            if cosine>=correlation_threshold: pairs.append(CouplingPair(names[i],names[j],cosine))
    status="FULL_COLUMN_RANK" if rank==p else "RANK_DEFICIENT"
    reason="augmented_local_jacobian_full_column_rank" if rank==p else "augmented_base_dh_tool_parameters_have_unresolved_local_directions"
    return FrameCouplingResult(True,status,reason,len(joint_poses),p,rank,singular,tuple(sorted(pairs,key=lambda x:-x.absolute_cosine)),names,state)
