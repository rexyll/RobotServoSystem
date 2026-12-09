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
        profile = result["inertial_torque_profile"]
        self.assertEqual(
            [item["segment"] for item in profile],
            ["acceleration", "constant_speed", "deceleration", "dwell"],
        )
        self.assertAlmostEqual(profile[0]["inertial_torque_nm"], torque)
        self.assertAlmostEqual(profile[2]["inertial_torque_nm"], -torque)
        self.assertAlmostEqual(profile[1]["inertial_torque_nm"], 0.0)
        self.assertAlmostEqual(profile[-1]["time_end_s"], 1.0)

    def test_unallocated_cycle_remainder_is_explicit_zero_inertia_segment(self):
        case = base_case()
        case["dwell_time_s"] = 0.2
        result = calculate_case(case)
        last = result["inertial_torque_profile"][-1]
        self.assertEqual(last["segment"], "unallocated_cycle_remainder")
        self.assertAlmostEqual(last["duration_s"], 0.2)
        self.assertAlmostEqual(last["inertial_torque_nm"], 0.0)


if __name__ == "__main__":
    unittest.main()
