import unittest

from audit_servo_safety_dependencies import audit_rows


def base_row(item_id="ITEM-1", physical="PHYS-1", **overrides):
    row = {
        "system_safety_function_id": "SF-GROUP",
        "item_id": item_id,
        "physical_component_id": physical,
        "boundary_id": "BOUNDARY-1",
        "parent_item_id": "",
        "axis_scope": "shared",
        "shared_across_axes": "yes",
        "count_in_system_function": "yes",
        "included_in_parent_boundary": "no",
        "dependency_class": "shared-single-point",
        "quantitative_method": "certified-subsystem-data",
        "quantitative_value": "1e-9",
        "ccf_assessment_id": "not-applicable",
    }
    row.update(overrides)
    return row


def codes(report, collection):
    return {item["code"] for item in report[collection]}


class DependencyAuditTests(unittest.TestCase):
    def test_one_shared_component_counted_once_is_valid(self):
        report = audit_rows([base_row()])
        self.assertTrue(report["ok"])

    def test_duplicate_shared_component_is_detected(self):
        report = audit_rows([base_row("ITEM-1", "SHARED-PLC"), base_row("ITEM-2", "SHARED-PLC")])
        self.assertIn("DUPLICATE_COUNTED_COMPONENT", codes(report, "errors"))

    def test_per_axis_components_are_not_treated_as_duplicates(self):
        report = audit_rows([
            base_row("DRIVE-A1", "DRIVE-A1", axis_scope="axis-specific", shared_across_axes="no"),
            base_row("DRIVE-A2", "DRIVE-A2", axis_scope="axis-specific", shared_across_axes="no"),
        ])
        self.assertTrue(report["ok"])

    def test_nested_certified_child_is_not_counted_again(self):
        parent = base_row("PARENT", "PLC-01")
        child = base_row("CHILD", "PLC-INTERNAL-FSOE", count_in_system_function="no",
                         included_in_parent_boundary="yes", parent_item_id="PARENT",
                         dependency_class="nested-certified-function")
        report = audit_rows([parent, child])
        self.assertNotIn("NESTED_DOUBLE_COUNT", codes(report, "errors"))
        self.assertNotIn("PARENT_NOT_FOUND", codes(report, "errors"))

    def test_nested_certified_child_counted_again_is_error(self):
        parent = base_row("PARENT", "PLC-01")
        child = base_row("CHILD", "PLC-INTERNAL-FSOE", count_in_system_function="yes",
                         included_in_parent_boundary="yes", parent_item_id="PARENT")
        report = audit_rows([parent, child])
        self.assertIn("NESTED_DOUBLE_COUNT", codes(report, "errors"))

    def test_missing_parent_boundary_is_error(self):
        child = base_row("CHILD", "INTERNAL-01", count_in_system_function="no",
                         included_in_parent_boundary="yes", parent_item_id="MISSING")
        report = audit_rows([child])
        self.assertIn("PARENT_NOT_FOUND", codes(report, "errors"))

    def test_black_channel_transport_counted_requires_justification(self):
        row = base_row("NETWORK", "ECAT-NET", dependency_class="black-channel-transport")
        report = audit_rows([row])
        self.assertIn("BLACK_CHANNEL_COUNTED", codes(report, "warnings"))

    def test_redundant_channel_group_requires_ccf_review_id(self):
        row = base_row("SENSOR", "SENSOR-GROUP", dependency_class="redundant-channel-group", ccf_assessment_id="TBD")
        report = audit_rows([row])
        self.assertIn("CCF_ASSESSMENT_MISSING", codes(report, "warnings"))

    def test_systematic_failure_cannot_be_beta_only(self):
        row = base_row("CONFIG", "SAFETY-CONFIG", dependency_class="systematic-common-cause",
                       quantitative_method="beta-factor")
        report = audit_rows([row])
        self.assertIn("SYSTEMATIC_AS_BETA", codes(report, "errors"))

    def test_shared_resource_scope_mismatch_is_error(self):
        row = base_row("SHARED", "PLC", axis_scope="axis-specific", shared_across_axes="yes")
        report = audit_rows([row])
        self.assertIn("SHARED_SCOPE_MISMATCH", codes(report, "errors"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
