#!/usr/bin/env python3
"""Robot servo fault causality and system impact model; deterministic, no hardware I/O."""
from __future__ import annotations
from dataclasses import dataclass
import unittest

RELATIONS = {"CAUSES", "PROPAGATES_TO", "CONTRIBUTES_TO", "CORRELATED_WITH"}
EVIDENCE_CLASSES = {"MECHANISM", "DEPENDENCY_MODEL", "TEMPORAL_ONLY"}
FAULT_STATES = {"ACTIVE", "CLEARED"}
SEVERITIES = {"INFO", "WARNING", "ERROR"}
NODE_STATUSES = {"OK", "WARN", "ERROR", "STALE", "UNKNOWN"}

@dataclass(frozen=True)
class Component:
    component_id: str
    component_type: str
    required: bool = True

@dataclass(frozen=True)
class CausalEdge:
    source_id: str
    target_id: str
    relation: str
    evidence_class: str
    evidence_ref: str

@dataclass(frozen=True)
class CausalGraph:
    components: tuple[Component, ...]
    edges: tuple[CausalEdge, ...]

@dataclass(frozen=True)
class FaultObservation:
    fault_id: str
    event_id: str
    component_id: str
    source_id: str
    device_epoch: str
    sequence: int
    namespace: str
    code: int
    severity: str
    state: str

@dataclass(frozen=True)
class FaultAnalysis:
    active_fault_ids: tuple[str, ...]
    root_fault_ids: tuple[str, ...]
    symptom_fault_ids: tuple[str, ...]
    correlated_pairs: tuple[tuple[str, str], ...]

@dataclass(frozen=True)
class Impact:
    component_id: str
    certainty: str
    path: tuple[str, ...]

def validate_graph(graph: CausalGraph) -> tuple[bool, str]:
    ids = [c.component_id for c in graph.components]
    if any(not x for x in ids) or len(set(ids)) != len(ids):
        return False, "missing_or_duplicate_component_id"
    known = set(ids)
    causal_edges: list[CausalEdge] = []
    seen_edges: set[tuple[str, str, str]] = set()
    for edge in graph.edges:
        if edge.relation not in RELATIONS:
            return False, "unknown_edge_relation"
        if edge.evidence_class not in EVIDENCE_CLASSES:
            return False, "unknown_evidence_class"
        if edge.source_id not in known or edge.target_id not in known:
            return False, "edge_endpoint_missing"
        if edge.source_id == edge.target_id:
            return False, "self_referential_edge"
        key = (edge.source_id, edge.target_id, edge.relation)
        if key in seen_edges:
            return False, "duplicate_edge"
        seen_edges.add(key)
        if not edge.evidence_ref:
            return False, "missing_edge_evidence"
        if edge.relation != "CORRELATED_WITH":
            if edge.evidence_class == "TEMPORAL_ONLY":
                return False, "temporal_cooccurrence_is_not_causal_evidence"
            causal_edges.append(edge)

    # Kahn topological check over causal edges only; correlation does not create causality.
    indegree = {node: 0 for node in known}
    outgoing = {node: [] for node in known}
    for edge in causal_edges:
        outgoing[edge.source_id].append(edge.target_id)
        indegree[edge.target_id] += 1
    ready = [node for node, degree in indegree.items() if degree == 0]
    visited = 0
    while ready:
        node = ready.pop()
        visited += 1
        for target in outgoing[node]:
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
    if visited != len(known):
        return False, "causal_cycle_detected"
    return True, "graph_valid"

def _causal_edges(graph: CausalGraph) -> tuple[CausalEdge, ...]:
    return tuple(e for e in graph.edges if e.relation != "CORRELATED_WITH")

def _reachable(graph: CausalGraph, source: str, target: str) -> bool:
    outgoing: dict[str, list[str]] = {}
    for edge in _causal_edges(graph):
        outgoing.setdefault(edge.source_id, []).append(edge.target_id)
    pending = [source]
    visited: set[str] = set()
    while pending:
        node = pending.pop()
        if node == target and node != source:
            return True
        if node in visited:
            continue
        visited.add(node)
        pending.extend(outgoing.get(node, []))
    return False

def analyze_faults(graph: CausalGraph,
                   observations: tuple[FaultObservation, ...]) -> tuple[bool, str, FaultAnalysis | None]:
    valid, reason = validate_graph(graph)
    if not valid:
        return False, reason, None
    component_ids = {c.component_id for c in graph.components}
    fault_ids: set[str] = set()
    event_ids: set[str] = set()
    for obs in observations:
        if not obs.fault_id or obs.fault_id in fault_ids:
            return False, "duplicate_or_missing_fault_id", None
        fault_ids.add(obs.fault_id)
        if not obs.event_id or obs.event_id in event_ids:
            return False, "duplicate_or_missing_event_id", None
        event_ids.add(obs.event_id)
        if obs.component_id not in component_ids:
            return False, "fault_component_missing", None
        if not obs.source_id or not obs.device_epoch or not obs.namespace:
            return False, "fault_provenance_missing", None
        if isinstance(obs.sequence, bool) or not isinstance(obs.sequence, int) or obs.sequence < 0:
            return False, "invalid_fault_sequence", None
        if isinstance(obs.code, bool) or not isinstance(obs.code, int) or not 0 <= obs.code <= 0xFFFFFFFF:
            return False, "invalid_fault_code", None
        if obs.severity not in SEVERITIES or obs.state not in FAULT_STATES:
            return False, "invalid_fault_state_or_severity", None

    active = tuple(o for o in observations if o.state == "ACTIVE")
    roots: list[str] = []
    symptoms: list[str] = []
    for current in active:
        upstream = any(
            other.fault_id != current.fault_id
            and _reachable(graph, other.component_id, current.component_id)
            for other in active
        )
        (symptoms if upstream else roots).append(current.fault_id)

    correlated: list[tuple[str, str]] = []
    for edge in graph.edges:
        if edge.relation != "CORRELATED_WITH":
            continue
        left = [o.fault_id for o in active if o.component_id == edge.source_id]
        right = [o.fault_id for o in active if o.component_id == edge.target_id]
        correlated.extend((a, b) for a in left for b in right)
    result = FaultAnalysis(
        tuple(o.fault_id for o in active),
        tuple(roots),
        tuple(symptoms),
        tuple(correlated),
    )
    return True, "faults_analyzed", result

def impact_scope(graph: CausalGraph, root_component_ids: tuple[str, ...]) -> tuple[bool, str, tuple[Impact, ...]]:
    valid, reason = validate_graph(graph)
    if not valid:
        return False, reason, ()
    known = {c.component_id for c in graph.components}
    if any(node not in known for node in root_component_ids):
        return False, "root_component_missing", ()
    outgoing: dict[str, list[CausalEdge]] = {}
    for edge in _causal_edges(graph):
        outgoing.setdefault(edge.source_id, []).append(edge)
    result: dict[str, Impact] = {}
    for root in root_component_ids:
        stack: list[tuple[str, tuple[str, ...], str]] = [(root, (root,), "CONFIRMED")]
        while stack:
            current, path, certainty = stack.pop()
            previous = result.get(current)
            if previous is None or (previous.certainty == "POTENTIAL" and certainty == "CONFIRMED"):
                result[current] = Impact(current, certainty, path)
            elif previous is not None:
                continue
            for edge in outgoing.get(current, []):
                next_certainty = "POTENTIAL" if (
                    certainty == "POTENTIAL" or edge.relation == "CONTRIBUTES_TO"
                ) else "CONFIRMED"
                stack.append((edge.target_id, path + (edge.target_id,), next_certainty))
    ordered = tuple(result[key] for key in sorted(result))
    return True, "impact_scope_computed", ordered

def aggregate_readiness(
    component_statuses: dict[str, str],
    required_components: frozenset[str],
    optional_components: frozenset[str] = frozenset(),
) -> tuple[bool, str]:
    if required_components & optional_components:
        return False, "required_optional_overlap"
    if any(value not in NODE_STATUSES for value in component_statuses.values()):
        return False, "unknown_component_status_value"
    if not required_components.issubset(set(component_statuses)):
        return True, "INDETERMINATE"
    required_values = [component_statuses[node] for node in required_components]
    if "ERROR" in required_values:
        return True, "BLOCKED"
    if any(state in {"STALE", "UNKNOWN"} for state in required_values):
        return True, "INDETERMINATE"
    if "WARN" in required_values:
        return True, "DEGRADED"
    optional_values = [component_statuses[node] for node in optional_components
                       if node in component_statuses]
    if any(state != "OK" for state in optional_values):
        return True, "DEGRADED"
    return True, "READY"

def make_graph(edges: tuple[CausalEdge, ...] = ()) -> CausalGraph:
    return CausalGraph((
        Component("drive_1", "DRIVE"),
        Component("axis_1", "AXIS"),
        Component("controller", "CONTROLLER"),
        Component("group", "MOTION_GROUP"),
        Component("task", "MOTION_TASK"),
        Component("robot", "ROBOT"),
        Component("sensor", "SENSOR", required=False),
    ), edges)

def edge(source: str, target: str, relation: str = "PROPAGATES_TO",
         evidence_class: str = "DEPENDENCY_MODEL", evidence_ref: str = "dep-map-v1") -> CausalEdge:
    return CausalEdge(source, target, relation, evidence_class, evidence_ref)

def fault(fault_id: str, component_id: str, **overrides) -> FaultObservation:
    values = dict(
        fault_id=fault_id, event_id=f"event-{fault_id}", component_id=component_id,
        source_id=f"source-{component_id}", device_epoch="boot-4", sequence=10,
        namespace="DRIVE_DIAG", code=0x2310, severity="ERROR", state="ACTIVE")
    values.update(overrides)
    return FaultObservation(**values)

class CausalGraphValidationTests(unittest.TestCase):
    def test_empty_edge_graph_is_valid(self):
        self.assertEqual(validate_graph(make_graph()), (True, "graph_valid"))
    def test_duplicate_component_id_is_rejected(self):
        g = make_graph()
        g = CausalGraph(g.components + (Component("drive_1", "DRIVE"),), ())
        self.assertEqual(validate_graph(g)[1], "missing_or_duplicate_component_id")
    def test_unknown_endpoint_is_rejected(self):
        self.assertEqual(validate_graph(make_graph((edge("unknown", "axis_1"),)))[1],
                         "edge_endpoint_missing")
    def test_self_edge_is_rejected(self):
        self.assertEqual(validate_graph(make_graph((edge("drive_1", "drive_1"),)))[1],
                         "self_referential_edge")
    def test_causal_cycle_is_rejected(self):
        g = make_graph((edge("drive_1", "axis_1"), edge("axis_1", "drive_1")))
        self.assertEqual(validate_graph(g)[1], "causal_cycle_detected")
    def test_correlation_cycle_does_not_create_causal_cycle(self):
        g = make_graph((
            edge("drive_1", "axis_1", "CORRELATED_WITH", "TEMPORAL_ONLY", "same-window"),
            edge("axis_1", "drive_1", "CORRELATED_WITH", "TEMPORAL_ONLY", "same-window")))
        self.assertEqual(validate_graph(g), (True, "graph_valid"))
    def test_temporal_cooccurrence_cannot_be_causal_evidence(self):
        self.assertEqual(validate_graph(make_graph((
            edge("drive_1", "axis_1", "CAUSES", "TEMPORAL_ONLY", "same-timestamp"),)))[1],
            "temporal_cooccurrence_is_not_causal_evidence")
    def test_causal_edge_requires_evidence_reference(self):
        self.assertEqual(validate_graph(make_graph((
            edge("drive_1", "axis_1", evidence_ref=""),)))[1],
            "missing_edge_evidence")
    def test_duplicate_edge_is_rejected(self):
        e = edge("drive_1", "axis_1")
        self.assertEqual(validate_graph(make_graph((e, e)))[1], "duplicate_edge")

class FaultAnalysisTests(unittest.TestCase):
    def test_single_fault_is_root(self):
        ok, _, result = analyze_faults(make_graph(), (fault("f1", "drive_1"),))
        self.assertTrue(ok)
        self.assertEqual(result.root_fault_ids, ("f1",))
        self.assertEqual(result.symptom_fault_ids, ())
    def test_drive_fault_propagated_to_axis_and_group_is_one_root(self):
        g = make_graph((
            edge("drive_1", "axis_1"),
            edge("axis_1", "controller"),
            edge("controller", "group"),
            edge("group", "task"),
            edge("task", "robot")))
        observations = (
            fault("drive-fault", "drive_1"),
            fault("axis-offline", "axis_1", code=0x2001),
            fault("group-aborted", "group", code=0x3001))
        ok, _, result = analyze_faults(g, observations)
        self.assertTrue(ok)
        self.assertEqual(result.root_fault_ids, ("drive-fault",))
        self.assertEqual(set(result.symptom_fault_ids), {"axis-offline", "group-aborted"})
    def test_two_faults_without_causal_edge_remain_two_roots(self):
        observations = (fault("f1", "drive_1"), fault("f2", "axis_1"))
        ok, _, result = analyze_faults(make_graph(), observations)
        self.assertTrue(ok)
        self.assertEqual(set(result.root_fault_ids), {"f1", "f2"})
    def test_correlation_does_not_make_secondary_symptom(self):
        g = make_graph((edge("drive_1", "axis_1", "CORRELATED_WITH",
                             "TEMPORAL_ONLY", "same-time-window"),))
        ok, _, result = analyze_faults(g, (
            fault("f1", "drive_1"), fault("f2", "axis_1")))
        self.assertTrue(ok)
        self.assertEqual(set(result.root_fault_ids), {"f1", "f2"})
        self.assertEqual(result.correlated_pairs, (("f1", "f2"),))
    def test_cleared_observation_is_not_active_root(self):
        ok, _, result = analyze_faults(make_graph(), (
            fault("f1", "drive_1", state="CLEARED"),))
        self.assertTrue(ok)
        self.assertEqual(result.active_fault_ids, ())
    def test_duplicate_fault_id_is_rejected(self):
        f = fault("same", "drive_1")
        self.assertEqual(analyze_faults(make_graph(), (f, f))[1],
                         "duplicate_or_missing_fault_id")
    def test_duplicate_event_id_is_rejected(self):
        f1 = fault("f1", "drive_1")
        f2 = fault("f2", "axis_1", event_id=f1.event_id)
        self.assertEqual(analyze_faults(make_graph(), (f1, f2))[1],
                         "duplicate_or_missing_event_id")
    def test_unknown_component_observation_is_rejected(self):
        self.assertEqual(analyze_faults(make_graph(), (
            fault("f1", "unregistered"),))[1], "fault_component_missing")
    def test_missing_provenance_is_rejected(self):
        self.assertEqual(analyze_faults(make_graph(), (
            fault("f1", "drive_1", device_epoch=""),))[1],
            "fault_provenance_missing")
    def test_cycle_invalidates_analysis(self):
        g = make_graph((edge("drive_1", "axis_1"), edge("axis_1", "drive_1")))
        self.assertEqual(analyze_faults(g, (fault("f1", "drive_1"),))[1],
                         "causal_cycle_detected")

class ImpactScopeTests(unittest.TestCase):
    def test_impact_scope_follows_causal_chain(self):
        g = make_graph((edge("drive_1", "axis_1"),
                        edge("axis_1", "controller"),
                        edge("controller", "group")))
        ok, _, impacts = impact_scope(g, ("drive_1",))
        self.assertTrue(ok)
        self.assertEqual({i.component_id for i in impacts},
                         {"drive_1", "axis_1", "controller", "group"})
    def test_correlation_is_not_in_impact_scope(self):
        g = make_graph((edge("drive_1", "axis_1", "CORRELATED_WITH",
                             "TEMPORAL_ONLY", "same-cycle"),))
        ok, _, impacts = impact_scope(g, ("drive_1",))
        self.assertTrue(ok)
        self.assertEqual({i.component_id for i in impacts}, {"drive_1"})
    def test_contributing_edge_marks_potential_impact(self):
        g = make_graph((edge("drive_1", "axis_1", "CONTRIBUTES_TO"),))
        ok, _, impacts = impact_scope(g, ("drive_1",))
        self.assertTrue(ok)
        values = {i.component_id: i.certainty for i in impacts}
        self.assertEqual(values["axis_1"], "POTENTIAL")
    def test_confirmed_propagation_keeps_confirmed_class(self):
        g = make_graph((edge("drive_1", "axis_1", "PROPAGATES_TO", "MECHANISM", "trace-1"),))
        ok, _, impacts = impact_scope(g, ("drive_1",))
        self.assertTrue(ok)
        values = {i.component_id: i.certainty for i in impacts}
        self.assertEqual(values["axis_1"], "CONFIRMED")
    def test_unknown_root_is_rejected(self):
        self.assertEqual(impact_scope(make_graph(), ("missing",))[1],
                         "root_component_missing")
    def test_multiple_roots_merge_impact_paths(self):
        g = make_graph((edge("drive_1", "controller"), edge("axis_1", "controller")))
        ok, _, impacts = impact_scope(g, ("drive_1", "axis_1"))
        self.assertTrue(ok)
        controller = next(i for i in impacts if i.component_id == "controller")
        self.assertEqual(controller.certainty, "CONFIRMED")

class SystemReadinessTests(unittest.TestCase):
    def test_all_required_ok_is_ready(self):
        self.assertEqual(aggregate_readiness(
            {"drive": "OK", "controller": "OK"},
            frozenset({"drive", "controller"})), (True, "READY"))
    def test_required_error_blocks(self):
        self.assertEqual(aggregate_readiness(
            {"drive": "ERROR", "controller": "OK"},
            frozenset({"drive", "controller"})), (True, "BLOCKED"))
    def test_required_warning_degrades(self):
        self.assertEqual(aggregate_readiness(
            {"drive": "WARN", "controller": "OK"},
            frozenset({"drive", "controller"})), (True, "DEGRADED"))
    def test_required_stale_makes_readiness_indeterminate(self):
        self.assertEqual(aggregate_readiness(
            {"drive": "STALE", "controller": "OK"},
            frozenset({"drive", "controller"})), (True, "INDETERMINATE"))
    def test_required_unknown_makes_readiness_indeterminate(self):
        self.assertEqual(aggregate_readiness(
            {"drive": "UNKNOWN", "controller": "OK"},
            frozenset({"drive", "controller"})), (True, "INDETERMINATE"))
    def test_missing_required_component_is_indeterminate(self):
        self.assertEqual(aggregate_readiness(
            {"drive": "OK"}, frozenset({"drive", "controller"})),
            (True, "INDETERMINATE"))
    def test_optional_component_error_degrades_not_blocks(self):
        self.assertEqual(aggregate_readiness(
            {"drive": "OK", "vision": "ERROR"},
            frozenset({"drive"}), frozenset({"vision"})), (True, "DEGRADED"))
    def test_required_and_optional_overlap_is_invalid(self):
        self.assertEqual(aggregate_readiness(
            {"drive": "OK"}, frozenset({"drive"}), frozenset({"drive"}))[1],
            "required_optional_overlap")
    def test_unknown_status_literal_is_rejected(self):
        self.assertEqual(aggregate_readiness(
            {"drive": "FAULT"}, frozenset({"drive"}))[1],
            "unknown_component_status_value")

if __name__ == "__main__":
    unittest.main()
