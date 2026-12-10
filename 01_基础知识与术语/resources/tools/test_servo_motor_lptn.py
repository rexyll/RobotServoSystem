import unittest

from servo_motor_lptn import calculate_lptn_case


def base_case():
    return {
        "case_id": "SYN-LPTN-4NODE",
        "evidence_type": "synthetic_calculation",
        "ambient_temperature_c": 25.0,
        "integration_step_s": 0.25,
        "max_cycle_count": 10000,
        "periodic_convergence_tolerance_c": 1e-6,
        "nodes": [
            {"id": "winding", "heat_capacity_j_per_k": 25.0, "initial_temperature_c": 25.0},
            {"id": "stator", "heat_capacity_j_per_k": 160.0, "initial_temperature_c": 25.0},
            {"id": "rotor", "heat_capacity_j_per_k": 120.0, "initial_temperature_c": 25.0},
            {"id": "housing", "heat_capacity_j_per_k": 300.0, "initial_temperature_c": 25.0},
        ],
        "edges": [
            {"id": "winding-stator", "node_a": "winding", "node_b": "stator", "thermal_resistance_k_per_w": 0.12},
            {"id": "stator-housing", "node_a": "stator", "node_b": "housing", "thermal_resistance_k_per_w": 0.08},
            {"id": "rotor-stator", "node_a": "rotor", "node_b": "stator", "thermal_resistance_k_per_w": 0.35},
            {"id": "rotor-housing", "node_a": "rotor", "node_b": "housing", "thermal_resistance_k_per_w": 0.20},
            {"id": "housing-ambient", "node_a": "housing", "node_b": "ambient", "thermal_resistance_k_per_w": 0.18},
        ],
        "loss_segments": [
            {"segment": "loaded", "duration_s": 2.0, "loss_components": [
                {"component": "stator_winding_copper", "thermal_node_id": "winding", "power_w": 45.0, "evidence_type": "synthetic_calculation"},
                {"component": "stator_iron", "thermal_node_id": "stator", "power_w": 20.0, "evidence_type": "synthetic_calculation"},
                {"component": "rotor_magnet_eddy", "thermal_node_id": "rotor", "power_w": 4.0, "evidence_type": "synthetic_calculation"},
                {"component": "mechanical_friction_windage", "thermal_node_id": "housing", "power_w": 8.0, "evidence_type": "synthetic_calculation"},
                {"component": "drive_converter", "thermal_node_id": None, "power_w": 18.0, "evidence_type": "synthetic_calculation"},
            ]},
            {"segment": "dwell", "duration_s": 2.0, "loss_components": [
                {"component": "stator_winding_copper", "thermal_node_id": "winding", "power_w": 10.0, "evidence_type": "synthetic_calculation"},
                {"component": "stator_iron", "thermal_node_id": "stator", "power_w": 5.0, "evidence_type": "synthetic_calculation"},
                {"component": "rotor_magnet_eddy", "thermal_node_id": "rotor", "power_w": 0.5, "evidence_type": "synthetic_calculation"},
                {"component": "mechanical_friction_windage", "thermal_node_id": "housing", "power_w": 1.0, "evidence_type": "synthetic_calculation"},
            ]},
        ],
    }


class MultiNodeThermalNetworkTests(unittest.TestCase):
    def test_zero_losses_preserve_initial_temperatures(self):
        case = base_case()
        for segment in case["loss_segments"]:
            for loss in segment["loss_components"]:
                loss["power_w"] = 0.0
        result = calculate_lptn_case(case)
        self.assertTrue(result["periodic_steady_state_reached"])
        for value in result["cycle_end_temperature_c"].values():
            self.assertAlmostEqual(value, 25.0)

    def test_heat_flows_from_winding_to_housing_and_peak_is_reported(self):
        result = calculate_lptn_case(base_case())
        end = result["cycle_end_temperature_c"]
        self.assertGreater(end["winding"], end["stator"])
        self.assertGreater(end["stator"], end["housing"])
        self.assertGreater(result["peak_temperature_final_cycle_c"]["winding"], 25.0)

    def test_unallocated_drive_loss_is_reported_but_not_injected(self):
        case = base_case()
        result = calculate_lptn_case(case)
        self.assertAlmostEqual(result["unallocated_loss_energy_j_per_cycle"], 36.0)
        without_drive = base_case()
        without_drive["loss_segments"][0]["loss_components"] = [
            x for x in without_drive["loss_segments"][0]["loss_components"]
            if x["component"] != "drive_converter"
        ]
        result_without = calculate_lptn_case(without_drive)
        self.assertEqual(result["cycle_end_temperature_c"], result_without["cycle_end_temperature_c"])

    def test_rejects_nodes_without_path_to_ambient(self):
        case = base_case()
        case["edges"] = [x for x in case["edges"] if x["id"] != "rotor-housing"]
        case["edges"] = [x for x in case["edges"] if x["id"] != "rotor-stator"]
        with self.assertRaisesRegex(ValueError, "lack a conduction path"):
            calculate_lptn_case(case)

    def test_rejects_unknown_loss_node_and_invalid_power(self):
        case = base_case()
        case["loss_segments"][0]["loss_components"][0]["thermal_node_id"] = "unknown"
        with self.assertRaisesRegex(ValueError, "unknown thermal node"):
            calculate_lptn_case(case)
        case = base_case()
        case["loss_segments"][0]["loss_components"][0]["power_w"] = -1.0
        with self.assertRaisesRegex(ValueError, ">= 0"):
            calculate_lptn_case(case)

    def test_rejects_duplicate_edges_and_invalid_thermal_resistance(self):
        case = base_case()
        case["edges"].append(dict(case["edges"][0], id="duplicate"))
        with self.assertRaisesRegex(ValueError, "duplicate thermal edge"):
            calculate_lptn_case(case)
        case = base_case()
        case["edges"][0]["thermal_resistance_k_per_w"] = 0.0
        with self.assertRaisesRegex(ValueError, "> 0"):
            calculate_lptn_case(case)


if __name__ == "__main__":
    unittest.main()
