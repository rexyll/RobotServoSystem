import math
import unittest

from servo_load_matching_calculator import calculate_case


def base_case():
    return {
        "case_id": "SYN-TEST-ROTARY",
        "mechanism_type": "rotary_direct",
        "load_inertia_motor_side_kg_m2": 0.0008,
        "motor_rotor_inertia_kg_m2": 0.00015,
        "gear_ratio_motor_to_load": 1.0,
        "transmission_efficiency": 0.95,
        "vertical_axis": False,
        "acceleration_time_s": 0.15,
        "constant_speed_time_s": 0.30,
        "deceleration_time_s": 0.15,
        "dwell_time_s": 0.40,
        "cycle_time_s": 1.0,
        "max_speed_rpm": 3000.0,
    }


class LoadMatchingCalculatorTests(unittest.TestCase):
    def test_rotary_inertia_torque_and_energy(self):
        result = calculate_case(base_case())
        omega = 3000.0 * 2.0 * math.pi / 60.0
        total_j = 0.00095
        self.assertAlmostEqual(result["motor_speed_rad_s"], omega)
        self.assertAlmostEqual(result["acceleration_inertial_torque_nm"], total_j * omega / 0.15)
        self.assertAlmostEqual(result["rotational_kinetic_energy_at_max_speed_j"], 0.5 * total_j * omega**2)
        self.assertEqual(result["verdict"], "NOT_A_SELECTION_OR_SAFETY_VERDICT")

    def test_vertical_ball_screw_gravity_torque(self):
        case = base_case()
        case.update({
            "case_id": "SYN-TEST-VERTICAL",
            "mechanism_type": "vertical_ball_screw",
            "vertical_axis": True,
            "load_mass_kg": 8.0,
            "screw_lead_m": 0.01,
            "gear_ratio_motor_to_load": 2.0,
            "transmission_efficiency": 0.9,
        })
        result = calculate_case(case)
        expected = 8.0 * 9.80665 * 0.01 / (2.0 * math.pi * 0.9 * 2.0)
        self.assertAlmostEqual(result["vertical_lifting_gravity_torque_magnitude_nm"], expected)
        self.assertGreater(result["required_motor_torque_profile"][0]["load_torque_motor_side_nm"], 0)

    def test_rejects_motion_segments_longer_than_cycle(self):
        case = base_case()
        case["dwell_time_s"] = 0.5
        with self.assertRaisesRegex(ValueError, "exceed"):
            calculate_case(case)

    def test_rejects_nonfinite_values(self):
        case = base_case()
        case["max_speed_rpm"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite"):
            calculate_case(case)

    def test_vertical_axis_requires_screw_and_mass(self):
        case = base_case()
        case["vertical_axis"] = True
        case["mechanism_type"] = "vertical_ball_screw"
        case["load_mass_kg"] = 5
        with self.assertRaisesRegex(ValueError, "screw_lead_m"):
            calculate_case(case)

    def test_signed_profile_and_inertial_cycle_rms(self):
        result = calculate_case(base_case())
        torque = result["acceleration_inertial_torque_nm"]
        expected_rms = math.sqrt((torque**2 * 0.15 + torque**2 * 0.15) / 1.0)
        self.assertAlmostEqual(result["inertial_cycle_rms_torque_nm"], expected_rms)
        profile = result["required_motor_torque_profile"]
        self.assertEqual(
            [item["segment"] for item in profile],
            ["acceleration", "constant_speed", "deceleration", "dwell"],
        )
        self.assertAlmostEqual(profile[0]["inertial_torque_nm"], torque)
        self.assertAlmostEqual(profile[2]["inertial_torque_nm"], -torque)
        self.assertAlmostEqual(profile[1]["inertial_torque_nm"], 0.0)
        self.assertAlmostEqual(profile[-1]["time_end_s"], 1.0)

    def test_unallocated_cycle_remainder_is_explicit(self):
        case = base_case()
        case["dwell_time_s"] = 0.2
        result = calculate_case(case)
        last = result["required_motor_torque_profile"][-1]
        self.assertEqual(last["segment"], "unallocated_cycle_remainder")
        self.assertAlmostEqual(last["duration_s"], 0.2)
        self.assertAlmostEqual(last["inertial_torque_nm"], 0.0)

    def test_signed_external_load_motoring_mapping(self):
        case = base_case()
        case.update({
            "gear_ratio_motor_to_load": 2.0,
            "transmission_efficiency_positive_direction": 0.9,
            "external_load_torque_load_side_nm": 10.0,
        })
        result = calculate_case(case)
        segment = result["required_motor_torque_profile"][1]
        self.assertEqual(segment["power_flow"], "motoring")
        self.assertAlmostEqual(segment["load_torque_motor_side_nm"], 10.0 / (2.0 * 0.9))

    def test_regenerative_mapping_uses_negative_travel_efficiency(self):
        case = base_case()
        case.update({
            "motion_direction": -1,
            "gear_ratio_motor_to_load": 2.0,
            "transmission_efficiency_positive_direction": 0.9,
            "transmission_efficiency_negative_direction": 0.8,
            "external_load_torque_load_side_nm": 10.0,
        })
        result = calculate_case(case)
        segment = result["required_motor_torque_profile"][1]
        self.assertEqual(segment["power_flow"], "regenerative")
        self.assertAlmostEqual(segment["transmission_efficiency_used"], 0.8)
        self.assertAlmostEqual(segment["load_torque_motor_side_nm"], 10.0 * 0.8 / 2.0)
        self.assertLess(result["motor_speed_rad_s"], 0)

    def test_friction_opposes_positive_and_negative_travel(self):
        positive = base_case()
        positive["friction_torque_load_side_nm"] = 2.0
        positive_result = calculate_case(positive)
        negative = base_case()
        negative.update({"motion_direction": -1, "friction_torque_load_side_nm": 2.0})
        negative_result = calculate_case(negative)
        p = positive_result["required_motor_torque_profile"][1]["load_torque_load_side_nm"]
        n = negative_result["required_motor_torque_profile"][1]["load_torque_load_side_nm"]
        self.assertAlmostEqual(p, 2.0)
        self.assertAlmostEqual(n, -2.0)

    def test_kinetic_friction_is_not_assumed_during_static_dwell(self):
        case = base_case()
        case["friction_torque_load_side_nm"] = 3.0
        result = calculate_case(case)
        dwell = result["required_motor_torque_profile"][3]
        self.assertAlmostEqual(dwell["load_torque_load_side_nm"], 0.0)
        self.assertEqual(dwell["power_flow"], "static_hold_approximation")

    def test_vertical_gravity_sign_changes_with_travel_direction(self):
        common = {
            "mechanism_type": "vertical_ball_screw",
            "vertical_axis": True,
            "load_mass_kg": 8.0,
            "screw_lead_m": 0.01,
            "gear_ratio_motor_to_load": 2.0,
            "transmission_efficiency": 0.9,
        }
        up = base_case()
        up.update(common)
        down = base_case()
        down.update(common)
        down["motion_direction"] = -1
        up_result = calculate_case(up)
        down_result = calculate_case(down)
        self.assertGreater(up_result["required_motor_torque_profile"][1]["load_torque_load_side_nm"], 0)
        self.assertLess(down_result["required_motor_torque_profile"][1]["load_torque_load_side_nm"], 0)

    def test_rejects_invalid_directional_efficiency_and_direction(self):
        case = base_case()
        case["transmission_efficiency_negative_direction"] = 1.1
        with self.assertRaisesRegex(ValueError, "efficiencies"):
            calculate_case(case)
        case = base_case()
        case["motion_direction"] = 0
        with self.assertRaisesRegex(ValueError, "motion_direction"):
            calculate_case(case)

    def test_rejects_negative_friction_magnitude(self):
        case = base_case()
        case["friction_torque_load_side_nm"] = -1.0
        with self.assertRaisesRegex(ValueError, ">= 0"):
            calculate_case(case)


if __name__ == "__main__":
    unittest.main()
