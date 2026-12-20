import math
import unittest
from servo_encoder_mt_velocity import estimate_m_method, estimate_t_method, estimate_hybrid_method

def m(**kw):
    a=dict(window_start_ns=0,window_end_ns=10_000_000,start_count=0,end_count=100,counts_per_revolution=4000,reference_clock_id="clock-v1"); a.update(kw); return estimate_m_method(**a)
def t(**kw):
    a=dict(edge_timestamps_ns=[0,1_000_000,2_000_000],edge_counts=[0,1,2],counts_per_revolution=4000,timer_tick_ns=100,reference_clock_id="clock-v1"); a.update(kw); return estimate_t_method(**a)
def h(**kw):
    a=dict(window_start_ns=0,window_end_ns=10_000_000,start_count=0,end_count=100,edge_timestamps_ns=[0,1_000_000,2_000_000],edge_counts=[0,1,2],counts_per_revolution=4000,timer_tick_ns=100,m_min_counts=8,t_min_period_ticks=10,reference_clock_id="clock-v1"); a.update(kw); return estimate_hybrid_method(**a)

class Tests(unittest.TestCase):
    def test_m_basic(self): self.assertAlmostEqual(m().velocity_rad_s,2*math.pi*100/4000/.01)
    def test_m_negative(self): self.assertEqual(m(start_count=100,end_count=0).direction,-1)
    def test_m_resolution(self): self.assertAlmostEqual(m().velocity_resolution_rad_s,2*math.pi/4000/.01)
    def test_m_zero(self): self.assertEqual(m(end_count=0).reason,"no_count_transition_in_window")
    def test_m_window(self): self.assertEqual(m(window_end_ns=0).reason,"invalid_m_method_window")
    def test_m_cpr(self): self.assertEqual(m(counts_per_revolution=0).reason,"invalid_counts_per_revolution")
    def test_m_bool(self): self.assertEqual(m(start_count=True).reason,"invalid_m_method_integer_input")
    def test_m_clock(self): self.assertEqual(m(reference_clock_id="").reason,"invalid_reference_clock_id")
    def test_m_midpoint(self): self.assertEqual(m().reference_time_ns,5_000_000)
    def test_m_bounds(self):
        r=m(); self.assertLessEqual(r.velocity_lower_bound_rad_s,r.velocity_rad_s); self.assertGreaterEqual(r.velocity_upper_bound_rad_s,r.velocity_rad_s)
    def test_t_basic(self): self.assertAlmostEqual(t().velocity_rad_s,2*math.pi/4000/.001)
    def test_t_multi_edge(self): self.assertEqual(t(edge_timestamps_ns=[0,1_000_000,2_000_000,3_000_000],edge_counts=[0,1,2,3]).counts_delta,3)
    def test_t_reverse(self): self.assertEqual(t(edge_counts=[3,2,1]).direction,-1)
    def test_t_uncertainty(self): self.assertGreater(t(timer_tick_ns=1000).velocity_upper_bound_rad_s-t(timer_tick_ns=1000).velocity_lower_bound_rad_s,0)
    def test_t_uncertainty_invalid(self): self.assertEqual(t(timer_tick_ns=2_000_000).reason,"timer_uncertainty_not_smaller_than_period")
    def test_t_timestamp_order(self): self.assertEqual(t(edge_timestamps_ns=[0,0,2_000_000]).reason,"edge_timestamps_not_strictly_increasing")
    def test_t_count_order(self): self.assertEqual(t(edge_counts=[0,2,1]).reason,"edge_counts_not_strictly_monotonic")
    def test_t_duplicate_count(self): self.assertEqual(t(edge_counts=[0,1,1]).reason,"edge_counts_not_strictly_monotonic")
    def test_t_insufficient(self): self.assertEqual(t(edge_timestamps_ns=[0],edge_counts=[0]).reason,"insufficient_or_mismatched_edge_events")
    def test_t_mismatch(self): self.assertEqual(t(edge_counts=[0]).reason,"insufficient_or_mismatched_edge_events")
    def test_t_bool_tick(self): self.assertEqual(t(timer_tick_ns=True).reason,"invalid_timer_tick")
    def test_t_clock(self): self.assertEqual(t(reference_clock_id="").reason,"invalid_reference_clock_id")
    def test_t_float_timestamp(self): self.assertEqual(t(edge_timestamps_ns=[0.0,1_000_000],edge_counts=[0,1]).reason,"invalid_edge_event_integer")
    def test_t_midpoint(self): self.assertEqual(t().reference_time_ns,1_000_000)
    def test_hybrid_prefers_m(self): self.assertEqual(h().method,"M")
    def test_hybrid_selects_t(self): self.assertEqual(h(end_count=2).method,"T")
    def test_hybrid_none(self): self.assertEqual(h(end_count=1,edge_timestamps_ns=[0,100,200],edge_counts=[0,1,2],timer_tick_ns=100,t_min_period_ticks=10).status,"INDETERMINATE")
    def test_hybrid_threshold(self): self.assertEqual(h(m_min_counts=0).reason,"invalid_hybrid_selection_threshold")
    def test_hybrid_t_timer_threshold(self): self.assertEqual(h(end_count=2,edge_timestamps_ns=[0,500,1000],edge_counts=[0,1,2],timer_tick_ns=100,t_min_period_ticks=11).status,"INDETERMINATE")
    def test_hybrid_reports_m_interval(self): self.assertEqual(h().reference_time_ns,5_000_000)
    def test_m_high_count_preference_reason(self): self.assertIn("M_preferred",h().selection_reason)
    def test_t_contains_nominal(self):
        r=t(); self.assertLessEqual(r.velocity_lower_bound_rad_s,r.velocity_rad_s); self.assertGreaterEqual(r.velocity_upper_bound_rad_s,r.velocity_rad_s)
    def test_t_noninteger_count(self): self.assertEqual(t(edge_counts=[0,1.5,2]).reason,"invalid_edge_event_integer")

if __name__ == "__main__": unittest.main()
