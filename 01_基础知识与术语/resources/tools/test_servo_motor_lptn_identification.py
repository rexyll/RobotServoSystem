import unittest

from servo_motor_lptn_identification import identify_lptn_conductances


def synthetic_identification_case():
    node_ids = ["winding", "stator", "housing"]
    capacities = {"winding": 50.0, "stator": 80.0, "housing": 120.0}
    edges = [
        {"id": "winding-stator", "node_a": "winding", "node_b": "stator"},
        {"id": "stator-housing", "node_a": "stator", "node_b": "housing"},
        {"id": "housing-ambient", "node_a": "housing", "node_b": "ambient"},
    ]
    conductance = {"winding-stator": 10.0, "stator-housing": 8.0, "housing-ambient": 4.0}
    temperatures = [
        {"winding": 31.0, "stator": 29.0, "housing": 27.0},
        {"winding": 33.0, "stator": 30.5, "housing": 28.2},
        {"winding": 36.0, "stator": 33.0, "housing": 30.0},
        {"winding": 39.0, "stator": 35.8, "housing": 31.7},
        {"winding": 44.0, "stator": 39.0, "housing": 34.5},
        {"winding": 48.0, "stator": 42.0, "housing": 37.2},
        {"winding": 53.0, "stator": 45.0, "housing": 40.0},
    ]
    times = [float(i) for i in range(len(temperatures))]
    measurements = [
        {"time_s": times[i], "ambient_temperature_c": 25.0, "temperatures_c": temperatures[i]}
        for i in range(len(times))
    ]
    intervals = []
    for k in range(len(times) - 1):
        next_t = temperatures[k + 1]
        powers = {}
        for node in node_ids:
            dtdt = (temperatures[k + 1][node] - temperatures[k][node]) / (times[k + 1] - times[k])
            conduction = 0.0
            if node == "winding":
                conduction += conductance["winding-stator"] * (next_t["stator"] - next_t["winding"])
            elif node == "stator":
                conduction += conductance["winding-stator"] * (next_t["winding"] - next_t["stator"])
                conduction += conductance["stator-housing"] * (next_t["housing"] - next_t["stator"])
            else:
                conduction += conductance["stator-housing"] * (next_t["stator"] - next_t["housing"])
                conduction += conductance["housing-ambient"] * (25.0 - next_t["housing"])
            # P = C*dT/dt - conduction, from the backward-Euler heat balance.
            powers[node] = capacities[node] * dtdt - conduction
        intervals.append({"losses_w": powers})
    return {
        "case_id": "SYN-LPTN-ID-001",
        "evidence_type": "synthetic_calculation",
        "nodes": [{"id": n, "heat_capacity_j_per_k": capacities[n]} for n in node_ids],
        "edges": edges,
        "measurements": measurements,
        "interval_losses": intervals,
    }


class LptnIdentificationTests(unittest.TestCase):
    def test_recovers_known_positive_conductances(self):
        result = identify_lptn_conductances(synthetic_identification_case())
        self.assertEqual(result["design_rank"], 3)
        self.assertEqual(result["identifiability_status"], "full_column_rank_and_conditioned")
        by_id = {edge["id"]: edge for edge in result["estimated_edges"]}
        self.assertAlmostEqual(by_id["winding-stator"]["thermal_conductance_w_per_k"], 10.0, places=7)
        self.assertAlmostEqual(by_id["stator-housing"]["thermal_conductance_w_per_k"], 8.0, places=7)
        self.assertAlmostEqual(by_id["housing-ambient"]["thermal_conductance_w_per_k"], 4.0, places=7)
        self.assertLess(result["residual_heat_balance_rmse_w"], 1e-6)

    def test_rejects_rank_deficient_temperature_excitation(self):
        case = synthetic_identification_case()
        for sample in case["measurements"]:
            sample["temperatures_c"]["winding"] = sample["temperatures_c"]["stator"]
        with self.assertRaisesRegex(ValueError, "not identifiable"):
            identify_lptn_conductances(case)

    def test_requires_synchronized_complete_measurements(self):
        case = synthetic_identification_case()
        del case["measurements"][2]["temperatures_c"]["housing"]
        with self.assertRaisesRegex(ValueError, "all node temperatures"):
            identify_lptn_conductances(case)

    def test_rejects_duplicate_or_unknown_edges(self):
        case = synthetic_identification_case()
        case["edges"].append(dict(case["edges"][0], id="duplicate"))
        with self.assertRaisesRegex(ValueError, "duplicate edge"):
            identify_lptn_conductances(case)
        case = synthetic_identification_case()
        case["edges"][0]["node_b"] = "absent"
        with self.assertRaisesRegex(ValueError, "invalid endpoint"):
            identify_lptn_conductances(case)

    def test_rejects_negative_interval_loss_power(self):
        case = synthetic_identification_case()
        case["interval_losses"][0]["losses_w"]["winding"] = -0.1
        with self.assertRaisesRegex(ValueError, "loss power must be >= 0"):
            identify_lptn_conductances(case)

    def test_rejects_nonmonotonic_time_and_interval_count_mismatch(self):
        case = synthetic_identification_case()
        case["measurements"][2]["time_s"] = case["measurements"][1]["time_s"]
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            identify_lptn_conductances(case)
        case = synthetic_identification_case()
        case["interval_losses"].pop()
        with self.assertRaisesRegex(ValueError, "count must equal"):
            identify_lptn_conductances(case)


if __name__ == "__main__":
    unittest.main()
