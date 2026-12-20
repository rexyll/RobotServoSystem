"""Offline M/T/hybrid incremental-encoder velocity estimator models."""
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class VelocityEstimate:
    accepted: bool
    status: str
    reason: str
    method: str
    direction: int
    velocity_rad_s: float
    velocity_resolution_rad_s: float
    velocity_lower_bound_rad_s: float
    velocity_upper_bound_rad_s: float
    interval_start_ns: int
    interval_end_ns: int
    reference_time_ns: int
    counts_delta: int
    counts_per_revolution: int
    timer_tick_ns: int
    measured_period_ns: int
    timer_period_uncertainty_ns: int
    pulse_count_in_window: int
    m_method_valid: bool
    t_method_valid: bool
    selection_reason: str

def _invalid(reason):
    return VelocityEstimate(False,"INDETERMINATE",reason,"NONE",0,0.,0.,0.,0.,0,0,0,0,0,0,0,0,0,False,False,reason)

def _integer(v, positive=False):
    return not isinstance(v,bool) and isinstance(v,int) and (v>0 if positive else v>=0) and v<=2**53

def _label(v):
    return isinstance(v,str) and bool(v) and v==v.strip() and len(v)<=128 and not any(ord(c)<32 or ord(c)==127 for c in v)

def _direction(d):
    return 1 if d>0 else (-1 if d<0 else 0)

def _estimate(method,delta,cpr,start,end,tick,uncertainty,pulses,m_valid,t_valid,reason):
    dt=end-start
    if dt<=0 or delta==0: return _invalid("zero_or_invalid_count_interval")
    velocity=(2*math.pi*float(delta)/float(cpr))/(dt/1e9)
    if not math.isfinite(velocity): return _invalid("velocity_arithmetic_overflow")
    if method=="M":
        resolution=(2*math.pi/float(cpr))/(dt/1e9)
        lower,upper=velocity-resolution,velocity+resolution
    else:
        lo,hi=dt-uncertainty,dt+uncertainty
        if lo<=0: return _invalid("timer_uncertainty_not_smaller_than_period")
        mag=abs(2*math.pi*float(delta)/float(cpr))
        a,b=mag/(hi/1e9),mag/(lo/1e9)
        lower,upper=(a,b) if delta>0 else (-b,-a)
        resolution=upper-lower
    if not all(math.isfinite(v) for v in (lower,upper,resolution)): return _invalid("velocity_bound_arithmetic_overflow")
    return VelocityEstimate(True,"ESTIMATE_AVAILABLE","estimate_valid_for_declared_interval",method,_direction(delta),velocity,resolution,lower,upper,start,end,start+dt//2,delta,cpr,tick,dt,uncertainty,pulses,m_valid,t_valid,reason)

def estimate_m_method(window_start_ns,window_end_ns,start_count,end_count,counts_per_revolution,reference_clock_id):
    if not all(_integer(v) for v in (window_start_ns,window_end_ns,start_count,end_count)): return _invalid("invalid_m_method_integer_input")
    if window_end_ns<=window_start_ns: return _invalid("invalid_m_method_window")
    if not _integer(counts_per_revolution,True): return _invalid("invalid_counts_per_revolution")
    if not _label(reference_clock_id): return _invalid("invalid_reference_clock_id")
    delta=end_count-start_count
    if delta==0: return _invalid("no_count_transition_in_window")
    return _estimate("M",delta,counts_per_revolution,window_start_ns,window_end_ns,0,0,abs(delta),True,False,"fixed_window_count_difference")

def estimate_t_method(edge_timestamps_ns,edge_counts,counts_per_revolution,timer_tick_ns,reference_clock_id):
    if not isinstance(edge_timestamps_ns,(tuple,list)) or not isinstance(edge_counts,(tuple,list)): return _invalid("edge_events_must_be_sequences")
    if len(edge_timestamps_ns)!=len(edge_counts) or len(edge_timestamps_ns)<2: return _invalid("insufficient_or_mismatched_edge_events")
    if not _integer(counts_per_revolution,True): return _invalid("invalid_counts_per_revolution")
    if not _integer(timer_tick_ns,True): return _invalid("invalid_timer_tick")
    if not _label(reference_clock_id): return _invalid("invalid_reference_clock_id")
    if not all(_integer(v) for v in list(edge_timestamps_ns)+list(edge_counts)): return _invalid("invalid_edge_event_integer")
    if any(b<=a for a,b in zip(edge_timestamps_ns,edge_timestamps_ns[1:])): return _invalid("edge_timestamps_not_strictly_increasing")
    diffs=[b-a for a,b in zip(edge_counts,edge_counts[1:])]
    if any(d==0 for d in diffs) or not (all(d>0 for d in diffs) or all(d<0 for d in diffs)): return _invalid("edge_counts_not_strictly_monotonic")
    delta=edge_counts[-1]-edge_counts[0]; dt=edge_timestamps_ns[-1]-edge_timestamps_ns[0]; uncertainty=timer_tick_ns
    if dt<=uncertainty: return _invalid("timer_uncertainty_not_smaller_than_period")
    return _estimate("T",delta,counts_per_revolution,edge_timestamps_ns[0],edge_timestamps_ns[-1],timer_tick_ns,uncertainty,abs(delta),False,True,"captured_edge_period")

def estimate_hybrid_method(window_start_ns,window_end_ns,start_count,end_count,edge_timestamps_ns,edge_counts,counts_per_revolution,timer_tick_ns,m_min_counts,t_min_period_ticks,reference_clock_id):
    if not _integer(m_min_counts,True) or not _integer(t_min_period_ticks,True): return _invalid("invalid_hybrid_selection_threshold")
    m=estimate_m_method(window_start_ns,window_end_ns,start_count,end_count,counts_per_revolution,reference_clock_id)
    t=estimate_t_method(edge_timestamps_ns,edge_counts,counts_per_revolution,timer_tick_ns,reference_clock_id)
    mv=m.accepted and abs(m.counts_delta)>=m_min_counts
    tv=t.accepted and t.measured_period_ns>=timer_tick_ns*t_min_period_ticks
    if mv: return _estimate("M",m.counts_delta,counts_per_revolution,m.interval_start_ns,m.interval_end_ns,0,0,abs(m.counts_delta),True,tv,"M_preferred_at_or_above_declared_window_count_threshold")
    if tv: return _estimate("T",t.counts_delta,counts_per_revolution,t.interval_start_ns,t.interval_end_ns,timer_tick_ns,t.timer_period_uncertainty_ns,abs(t.counts_delta),False,True,"T_selected_below_declared_M_count_threshold")
    return _invalid("neither_M_count_threshold_nor_T_timer_resolution_condition_satisfied")
