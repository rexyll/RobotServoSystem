"Synthetic encoder timestamp, clock mapping and feedback alignment model."
from __future__ import annotations
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class ClockSyncPair:
    local_timestamp_ns: int
    reference_timestamp_ns: int
    sequence: int
    sample_window_id: str
    local_clock_id: str
    reference_clock_id: str
    operation_epoch: str

@dataclass(frozen=True)
class ClockMapping:
    accepted: bool
    status: str
    reason: str
    local_clock_id: str
    reference_clock_id: str
    operation_epoch: str
    local_anchor_ns: float
    reference_anchor_ns: float
    scale: float
    drift_ppm: float
    residual_rms_ns: float
    residual_max_abs_ns: float
    pair_count: int
    def to_reference_ns(self, local_timestamp_ns: int) -> float:
        if not self.accepted or not _int(local_timestamp_ns):
            raise ValueError("accepted mapping and integer timestamp required")
        return self.reference_anchor_ns + self.scale * (local_timestamp_ns-self.local_anchor_ns)

@dataclass(frozen=True)
class TimedEncoderSample:
    local_timestamp_ns: int
    joint_position_rad_unwrapped: float
    sequence: int
    sample_window_id: str
    local_clock_id: str
    operation_epoch: str
    measurement_valid: bool = True
    timestamp_valid: bool = True
    timestamp_uncertainty_ns: int = 0

@dataclass(frozen=True)
class TimingAssessment:
    accepted: bool
    status: str
    reason: str
    sample_count: int
    periods_ns: tuple[float,...]
    jitter_ns: tuple[float,...]
    jitter_rms_ns: float | None
    jitter_max_abs_ns: float | None
    max_time_uncertainty_ns: float | None
    mapped_timestamps_ns: tuple[float,...]

@dataclass(frozen=True)
class AlignedPosition:
    accepted: bool
    status: str
    reason: str
    target_reference_timestamp_ns: int
    joint_position_rad: float | None
    interpolation_fraction: float | None
    bracket_gap_ns: float | None
    time_uncertainty_bound_ns: float | None
    interpolation_error_bound_rad: float | None
    source_sequences: tuple[int,...]

@dataclass(frozen=True)
class VelocityEstimate:
    accepted: bool
    status: str
    reason: str
    velocity_rad_s: float | None
    elapsed_time_ns: float | None
    time_uncertainty_bound_ns: float | None
    source_sequences: tuple[int,...]

def _int(x):
    return isinstance(x,int) and not isinstance(x,bool)

def _finite(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)

def _bad_mapping(reason,n=0,local="",ref="",epoch=""):
    return ClockMapping(False,"INDETERMINATE",reason,local,ref,epoch,0.,0.,1.,0.,0.,0.,n)

def fit_clock_mapping(sync_pairs,max_abs_drift_ppm,max_residual_ns):
    if not isinstance(sync_pairs,tuple) or len(sync_pairs)<3:
        return _bad_mapping("at_least_three_sync_pairs_required")
    if not _finite(max_abs_drift_ppm) or max_abs_drift_ppm<=0:
        return _bad_mapping("invalid_max_drift_bound",len(sync_pairs))
    if not _finite(max_residual_ns) or max_residual_ns<=0:
        return _bad_mapping("invalid_max_residual_bound",len(sync_pairs))
    first=sync_pairs[0]
    if not isinstance(first,ClockSyncPair): return _bad_mapping("invalid_sync_pair_type")
    lid,rid,epoch=first.local_clock_id,first.reference_clock_id,first.operation_epoch
    if not all(isinstance(v,str) and v for v in (lid,rid,epoch)) or lid==rid:
        return _bad_mapping("invalid_clock_identity",len(sync_pairs),lid,rid,epoch)
    xs,ys,windows=[],[],set()
    prev=0
    for p in sync_pairs:
        if not isinstance(p,ClockSyncPair): return _bad_mapping("invalid_sync_pair_type",len(xs),lid,rid,epoch)
        if (p.local_clock_id,p.reference_clock_id,p.operation_epoch)!=(lid,rid,epoch):
            return _bad_mapping("clock_identity_or_epoch_mismatch",len(xs),lid,rid,epoch)
        if not _int(p.local_timestamp_ns) or not _int(p.reference_timestamp_ns):
            return _bad_mapping("invalid_sync_timestamp",len(xs),lid,rid,epoch)
        if not _int(p.sequence) or p.sequence!=prev+1:
            return _bad_mapping("sync_sequence_gap_or_regression",len(xs),lid,rid,epoch)
        if not isinstance(p.sample_window_id,str) or not p.sample_window_id or p.sample_window_id in windows:
            return _bad_mapping("missing_or_duplicate_sync_window",len(xs),lid,rid,epoch)
        if xs and (p.local_timestamp_ns<=xs[-1] or p.reference_timestamp_ns<=ys[-1]):
            return _bad_mapping("sync_timestamps_not_strictly_increasing",len(xs),lid,rid,epoch)
        prev=p.sequence; windows.add(p.sample_window_id); xs.append(p.local_timestamp_ns); ys.append(p.reference_timestamp_ns)
    x0,y0=xs[0],ys[0]
    dx=[float(v-x0) for v in xs]; dy=[float(v-y0) for v in ys]
    mx,my=sum(dx)/len(dx),sum(dy)/len(dy)
    var=sum((v-mx)**2 for v in dx)
    if var<=0: return _bad_mapping("local_clock_sync_span_is_zero",len(xs),lid,rid,epoch)
    scale=sum((dx[i]-mx)*(dy[i]-my) for i in range(len(dx)))/var
    if not _finite(scale) or scale<=0: return _bad_mapping("invalid_clock_scale",len(xs),lid,rid,epoch)
    anchor_l=float(x0)+mx; anchor_r=float(y0)+my
    residuals=[dy[i]-(my+scale*(dx[i]-mx)) for i in range(len(dx))]
    rms=math.sqrt(sum(v*v for v in residuals)/len(residuals)); maximum=max(abs(v) for v in residuals)
    drift=(scale-1.)*1e6
    if abs(drift)>max_abs_drift_ppm:
        return ClockMapping(False,"CLOCK_DRIFT_BUDGET_EXCEEDED","fitted_clock_drift_exceeds_declared_bound",
                            lid,rid,epoch,anchor_l,anchor_r,scale,drift,rms,maximum,len(xs))
    if maximum>max_residual_ns:
        return ClockMapping(False,"CLOCK_RESIDUAL_BUDGET_EXCEEDED","clock_fit_residual_exceeds_declared_bound",
                            lid,rid,epoch,anchor_l,anchor_r,scale,drift,rms,maximum,len(xs))
    return ClockMapping(True,"CLOCK_MAPPING_VALID","affine_clock_mapping_fit_within_declared_bounds",
                        lid,rid,epoch,anchor_l,anchor_r,scale,drift,rms,maximum,len(xs))

def _validate_sample(s,m):
    if not isinstance(s,TimedEncoderSample): return "invalid_encoder_sample_type"
    if not _int(s.local_timestamp_ns) or not _finite(s.joint_position_rad_unwrapped):
        return "invalid_sample_timestamp_or_position"
    if not _int(s.sequence) or s.sequence<1: return "invalid_sample_sequence"
    if not isinstance(s.sample_window_id,str) or not s.sample_window_id: return "missing_sample_window"
    if s.local_clock_id!=m.local_clock_id or s.operation_epoch!=m.operation_epoch:
        return "sample_clock_or_epoch_mismatch"
    if not isinstance(s.measurement_valid,bool) or not s.measurement_valid: return "measurement_not_valid"
    if not isinstance(s.timestamp_valid,bool) or not s.timestamp_valid: return "timestamp_not_valid"
    if not _int(s.timestamp_uncertainty_ns) or s.timestamp_uncertainty_ns<0:
        return "invalid_timestamp_uncertainty"
    return None

def assess_sample_timing(samples,mapping,expected_period_ns,max_abs_jitter_ns,max_time_uncertainty_ns):
    if not isinstance(mapping,ClockMapping) or not mapping.accepted:
        return TimingAssessment(False,"INDETERMINATE","valid_clock_mapping_required",0,(),(),None,None,None,())
    if not isinstance(samples,tuple) or len(samples)<2:
        return TimingAssessment(False,"INDETERMINATE","at_least_two_samples_required",0,(),(),None,None,None,())
    if not _int(expected_period_ns) or expected_period_ns<=0:
        return TimingAssessment(False,"INDETERMINATE","invalid_expected_period",len(samples),(),(),None,None,None,())
    if not _finite(max_abs_jitter_ns) or max_abs_jitter_ns<0:
        return TimingAssessment(False,"INDETERMINATE","invalid_jitter_budget",len(samples),(),(),None,None,None,())
    if not _finite(max_time_uncertainty_ns) or max_time_uncertainty_ns<0:
        return TimingAssessment(False,"INDETERMINATE","invalid_time_uncertainty_budget",len(samples),(),(),None,None,None,())
    mapped=[]; windows=set(); prev=0
    for s in samples:
        why=_validate_sample(s,mapping)
        if why: return TimingAssessment(False,"INDETERMINATE",why,len(mapped),(),(),None,None,None,tuple(mapped))
        if s.sequence!=prev+1:
            return TimingAssessment(False,"INDETERMINATE","sample_sequence_gap_or_regression",len(mapped),(),(),None,None,None,tuple(mapped))
        if s.sample_window_id in windows:
            return TimingAssessment(False,"INDETERMINATE","duplicate_sample_window",len(mapped),(),(),None,None,None,tuple(mapped))
        prev=s.sequence; windows.add(s.sample_window_id); mapped.append(mapping.to_reference_ns(s.local_timestamp_ns))
    periods=[mapped[i]-mapped[i-1] for i in range(1,len(mapped))]
    if any(v<=0 for v in periods):
        return TimingAssessment(False,"INDETERMINATE","mapped_sample_timestamps_not_increasing",len(samples),(),(),None,None,None,tuple(mapped))
    jitter=tuple(v-expected_period_ns for v in periods)
    rms=math.sqrt(sum(v*v for v in jitter)/len(jitter)); max_j=max(abs(v) for v in jitter)
    uncertainty=max(s.timestamp_uncertainty_ns+mapping.residual_max_abs_ns for s in samples)
    if max_j>max_abs_jitter_ns:
        status,reason="JITTER_BUDGET_EXCEEDED","sample_period_jitter_exceeds_declared_bound"
    elif uncertainty>max_time_uncertainty_ns:
        status,reason="TIME_UNCERTAINTY_BUDGET_EXCEEDED","sample_timestamp_uncertainty_exceeds_declared_bound"
    else:
        status,reason="TIMING_WITHIN_BUDGET","sample_timing_and_timestamp_uncertainty_within_declared_bounds"
    return TimingAssessment(True,status,reason,len(samples),tuple(periods),jitter,rms,max_j,uncertainty,tuple(mapped))

def interpolate_joint_position(samples,mapping,target_reference_timestamp_ns,max_interpolation_gap_ns,
                               max_time_uncertainty_ns,max_abs_acceleration_rad_s2):
    def bad(reason,seq=()):
        return AlignedPosition(False,"INDETERMINATE",reason,target_reference_timestamp_ns,None,None,None,None,None,tuple(seq))
    if not isinstance(mapping,ClockMapping) or not mapping.accepted: return bad("valid_clock_mapping_required")
    if not _int(target_reference_timestamp_ns): return bad("invalid_target_timestamp")
    if not _int(max_interpolation_gap_ns) or max_interpolation_gap_ns<=0: return bad("invalid_max_interpolation_gap")
    if not _finite(max_time_uncertainty_ns) or max_time_uncertainty_ns<0: return bad("invalid_time_uncertainty_budget")
    if not _finite(max_abs_acceleration_rad_s2) or max_abs_acceleration_rad_s2<0: return bad("invalid_acceleration_bound")
    if not isinstance(samples,tuple) or len(samples)<2: return bad("at_least_two_samples_required")
    mapped=[]; windows=set()
    for s in samples:
        why=_validate_sample(s,mapping)
        if why: return bad(why)
        if s.sample_window_id in windows: return bad("duplicate_sample_window")
        windows.add(s.sample_window_id); mapped.append(mapping.to_reference_ns(s.local_timestamp_ns))
    if any(mapped[i]>=mapped[i+1] for i in range(len(mapped)-1)):
        return bad("mapped_sample_timestamps_not_strictly_increasing")
    for s,t in zip(samples,mapped):
        if abs(target_reference_timestamp_ns-t)<0.5:
            u=s.timestamp_uncertainty_ns+mapping.residual_max_abs_ns
            if u>max_time_uncertainty_ns: return bad("time_uncertainty_budget_exceeded",(s.sequence,))
            return AlignedPosition(True,"EXACT_SAMPLE","target_matches_a_valid_sample_timestamp",
                                   target_reference_timestamp_ns,s.joint_position_rad_unwrapped,0.,0.,u,0.,(s.sequence,))
    bracket=None
    for i in range(len(mapped)-1):
        if mapped[i]<target_reference_timestamp_ns<mapped[i+1]: bracket=(i,i+1); break
    if bracket is None: return bad("target_outside_sample_bracket_no_extrapolation")
    i,j=bracket; a,b=samples[i],samples[j]
    if b.sequence!=a.sequence+1: return bad("sample_sequence_gap_in_interpolation_bracket",(a.sequence,b.sequence))
    gap=mapped[j]-mapped[i]
    if gap>max_interpolation_gap_ns: return bad("interpolation_gap_exceeds_declared_bound",(a.sequence,b.sequence))
    uncertainty=max(a.timestamp_uncertainty_ns,b.timestamp_uncertainty_ns)+mapping.residual_max_abs_ns
    if uncertainty>max_time_uncertainty_ns: return bad("time_uncertainty_budget_exceeded",(a.sequence,b.sequence))
    lam=(target_reference_timestamp_ns-mapped[i])/gap
    q=a.joint_position_rad_unwrapped+lam*(b.joint_position_rad_unwrapped-a.joint_position_rad_unwrapped)
    gap_s=gap/1e9
    err=max_abs_acceleration_rad_s2*gap_s*gap_s*lam*(1.-lam)/2.
    return AlignedPosition(True,"INTERPOLATED","bracketed_linear_interpolation_with_acceleration_bound",
                           target_reference_timestamp_ns,q,lam,gap,uncertainty,err,(a.sequence,b.sequence))

def estimate_velocity(first,second,mapping,max_time_uncertainty_ns):
    def bad(reason):
        return VelocityEstimate(False,"INDETERMINATE",reason,None,None,None,())
    if not isinstance(mapping,ClockMapping) or not mapping.accepted: return bad("valid_clock_mapping_required")
    r1,r2=_validate_sample(first,mapping),_validate_sample(second,mapping)
    if r1 or r2: return bad(r1 or r2)
    if second.sequence!=first.sequence+1: return bad("sample_sequence_gap_or_regression")
    if first.sample_window_id==second.sample_window_id: return bad("duplicate_sample_window")
    t1,t2=mapping.to_reference_ns(first.local_timestamp_ns),mapping.to_reference_ns(second.local_timestamp_ns)
    dt=t2-t1
    if dt<=0: return bad("mapped_sample_timestamps_not_increasing")
    u=first.timestamp_uncertainty_ns+second.timestamp_uncertainty_ns+2.*mapping.residual_max_abs_ns
    if not _finite(max_time_uncertainty_ns) or max_time_uncertainty_ns<0: return bad("invalid_time_uncertainty_budget")
    if u>max_time_uncertainty_ns:
        return VelocityEstimate(False,"TIME_UNCERTAINTY_BUDGET_EXCEEDED","velocity_timestamp_uncertainty_exceeds_declared_bound",
                                None,dt,u,(first.sequence,second.sequence))
    v=(second.joint_position_rad_unwrapped-first.joint_position_rad_unwrapped)/(dt/1e9)
    return VelocityEstimate(True,"VELOCITY_ESTIMATED_FROM_ACTUAL_TIMESTAMPS","velocity_uses_mapped_sample_time_difference",
                            v,dt,u,(first.sequence,second.sequence))
