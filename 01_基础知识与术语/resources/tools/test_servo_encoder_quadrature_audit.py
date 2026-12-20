import unittest

from servo_encoder_quadrature_audit import audit_quadrature_samples


class QuadratureAuditTests(unittest.TestCase):
    def test_default_positive_gray_cycle_counts_forward(self):
        result = audit_quadrature_samples(
            [(0, 0), (10, 1), (20, 3), (30, 2), (40, 0)]
        )
        self.assertTrue(result.accepted)
        self.assertEqual(result.status, "CLEAN_SEQUENCE")
        self.assertEqual(
            [item.count_delta for item in result.transitions],
            [1, 1, 1, 1],
        )
        self.assertEqual(result.transitions[-1].relative_count, 4)

    def test_reverse_gray_cycle_counts_reverse(self):
        result = audit_quadrature_samples(
            [(0, 0), (10, 2), (20, 3), (30, 1), (40, 0)]
        )
        self.assertEqual(
            [item.count_delta for item in result.transitions],
            [-1, -1, -1, -1],
        )
        self.assertEqual(result.transitions[-1].relative_count, -4)

    def test_all_eight_legal_directional_edges_are_classified(self):
        states = (0, 1, 3, 2)
        timestamp = 0
        for state in states:
            state_index = states.index(state)
            for neighbor in (states[(state_index + 1) % 4],
                             states[(state_index - 1) % 4]):
                result = audit_quadrature_samples([(timestamp, state), (timestamp + 1, neighbor)])
                self.assertTrue(result.accepted)
                self.assertIn(result.transitions[0].classification, ("FORWARD", "REVERSE"))
                timestamp += 2

    def test_repeated_state_is_no_change_not_an_error(self):
        result = audit_quadrature_samples([(0, 0), (10, 0), (20, 0), (30, 1)])
        self.assertEqual(result.status, "CLEAN_SEQUENCE")
        self.assertEqual(result.no_change_sample_count, 2)
        self.assertEqual(result.legal_transition_count, 1)
        self.assertEqual(result.transitions[0].classification, "NO_CHANGE")

    def test_repeated_state_does_not_refresh_last_edge_time(self):
        result = audit_quadrature_samples([(0, 0), (10, 0), (20, 0), (35, 1)])
        self.assertEqual(result.transitions[-1].elapsed_since_last_edge_ns, 35)

    def test_diagonal_transition_is_ambiguous_not_directional(self):
        result = audit_quadrature_samples([(0, 0), (10, 3)])
        event = result.transitions[0]
        self.assertEqual(result.status, "DISCONTINUITY_DETECTED")
        self.assertEqual(event.classification, "AMBIGUOUS_TWO_BIT_TRANSITION")
        self.assertIsNone(event.count_delta)
        self.assertEqual(result.invalid_transition_indices, (1,))

    def test_both_diagonal_pairs_are_ambiguous(self):
        for start, end in ((0, 3), (1, 2), (2, 1), (3, 0)):
            result = audit_quadrature_samples([(0, start), (1, end)])
            self.assertEqual(
                result.transitions[0].classification,
                "AMBIGUOUS_TWO_BIT_TRANSITION",
            )

    def test_discontinuity_increments_continuity_epoch(self):
        result = audit_quadrature_samples(
            [(0, 0), (10, 1), (20, 2), (30, 3), (40, 2)]
        )
        self.assertEqual(result.transitions[0].continuity_epoch, 0)
        self.assertEqual(result.transitions[1].continuity_epoch, 1)
        self.assertEqual(result.transitions[2].continuity_epoch, 1)

    def test_relative_count_resets_at_discontinuity(self):
        result = audit_quadrature_samples(
            [(0, 0), (10, 1), (20, 2), (30, 3), (40, 2)]
        )
        self.assertEqual(result.transitions[0].relative_count, 1)
        self.assertEqual(result.transitions[1].relative_count, 0)
        self.assertEqual(result.transitions[2].relative_count, -1)

    def test_direction_after_discontinuity_is_relative_to_new_baseline(self):
        result = audit_quadrature_samples([(0, 0), (10, 3), (20, 2), (30, 0)])
        self.assertEqual(result.transitions[0].classification, "AMBIGUOUS_TWO_BIT_TRANSITION")
        self.assertEqual(result.transitions[1].classification, "FORWARD")
        self.assertEqual(result.transitions[2].classification, "FORWARD")
        self.assertEqual(result.transitions[2].relative_count, 2)

    def test_no_elapsed_interval_is_reported_across_invalid_jump(self):
        result = audit_quadrature_samples([(0, 0), (10, 3), (40, 2)])
        self.assertIsNone(result.transitions[0].elapsed_since_last_edge_ns)
        self.assertEqual(result.transitions[1].elapsed_since_last_edge_ns, 30)

    def test_no_count_is_carried_across_invalid_jump(self):
        result = audit_quadrature_samples([(0, 0), (10, 3), (20, 2)])
        self.assertEqual(result.transitions[-1].relative_count, 1)
        self.assertEqual(result.transitions[-1].continuity_epoch, 1)

    def test_custom_reversed_positive_sequence_changes_sign_convention(self):
        result = audit_quadrature_samples(
            [(0, 0), (10, 2), (20, 3)],
            positive_state_sequence=(0, 2, 3, 1),
        )
        self.assertEqual([x.count_delta for x in result.transitions], [1, 1])

    def test_no_change_after_invalid_keeps_new_epoch(self):
        result = audit_quadrature_samples([(0, 0), (10, 3), (20, 3), (30, 2)])
        self.assertEqual(result.transitions[1].classification, "NO_CHANGE")
        self.assertEqual(result.transitions[1].continuity_epoch, 1)
        self.assertEqual(result.transitions[2].continuity_epoch, 1)

    def test_legal_reverse_after_forward_is_valid_direction_change(self):
        result = audit_quadrature_samples([(0, 0), (10, 1), (20, 0)])
        self.assertEqual(
            [x.classification for x in result.transitions],
            ["FORWARD", "REVERSE"],
        )
        self.assertEqual(result.transitions[-1].relative_count, 0)

    def test_all_four_states_are_supported_as_initial_baselines(self):
        for state in range(4):
            result = audit_quadrature_samples([(0, state), (1, (state + 1) % 4)])
            self.assertTrue(result.accepted)

    def test_valid_input_does_not_modify_samples(self):
        samples = [(0, 0), (1, 1), (2, 3)]
        before = samples[:]
        audit_quadrature_samples(samples)
        self.assertEqual(samples, before)

    def test_transition_records_are_immutable_tuples(self):
        result = audit_quadrature_samples([(0, 0), (1, 1)])
        self.assertIsInstance(result.transitions, tuple)
        self.assertIsInstance(result.invalid_transition_indices, tuple)

    def test_invalid_input_returns_no_partial_transitions(self):
        result = audit_quadrature_samples([(0, 0), (1, 1), (2, 9)])
        self.assertFalse(result.accepted)
        self.assertEqual(result.transitions, ())

    def test_empty_samples_are_indeterminate(self):
        self.assertEqual(audit_quadrature_samples([]).status, "INDETERMINATE")

    def test_single_sample_is_indeterminate(self):
        self.assertEqual(
            audit_quadrature_samples([(0, 0)]).reason,
            "at_least_two_samples_required",
        )

    def test_non_sequence_samples_are_rejected(self):
        self.assertEqual(
            audit_quadrature_samples("00").reason,
            "samples_must_be_tuple_or_list",
        )

    def test_sample_pair_must_have_two_fields(self):
        self.assertEqual(
            audit_quadrature_samples([(0, 0), (1,)]).reason,
            "sample_must_be_timestamp_state_pair",
        )

    def test_boolean_timestamp_is_rejected(self):
        self.assertEqual(
            audit_quadrature_samples([(0, 0), (True, 1)]).reason,
            "invalid_sample_timestamp",
        )

    def test_negative_timestamp_is_rejected(self):
        self.assertEqual(
            audit_quadrature_samples([(0, 0), (-1, 1)]).reason,
            "invalid_sample_timestamp",
        )

    def test_float_timestamp_is_rejected(self):
        self.assertEqual(
            audit_quadrature_samples([(0, 0), (1.5, 1)]).reason,
            "invalid_sample_timestamp",
        )

    def test_timestamp_above_exact_integer_range_is_rejected(self):
        self.assertEqual(
            audit_quadrature_samples([(0, 0), (2**53 + 1, 1)]).reason,
            "invalid_sample_timestamp",
        )

    def test_duplicate_or_nonmonotonic_timestamps_are_rejected(self):
        for samples in (
            [(0, 0), (0, 1)],
            [(0, 0), (2, 1), (1, 3)],
        ):
            self.assertEqual(
                audit_quadrature_samples(samples).reason,
                "sample_timestamps_not_strictly_increasing",
            )

    def test_boolean_state_is_rejected(self):
        self.assertEqual(
            audit_quadrature_samples([(0, 0), (1, True)]).reason,
            "invalid_quadrature_state",
        )

    def test_float_state_is_rejected(self):
        self.assertEqual(
            audit_quadrature_samples([(0, 0), (1, 1.0)]).reason,
            "invalid_quadrature_state",
        )

    def test_out_of_range_state_is_rejected(self):
        self.assertEqual(
            audit_quadrature_samples([(0, 0), (1, 4)]).reason,
            "invalid_quadrature_state",
        )

    def test_positive_sequence_must_be_a_sequence(self):
        self.assertEqual(
            audit_quadrature_samples(
                [(0, 0), (1, 1)], positive_state_sequence="0132"
            ).reason,
            "positive_sequence_must_be_tuple_or_list",
        )

    def test_positive_sequence_must_have_four_states(self):
        self.assertEqual(
            audit_quadrature_samples(
                [(0, 0), (1, 1)], positive_state_sequence=(0, 1, 3)
            ).reason,
            "positive_sequence_must_contain_four_states",
        )

    def test_positive_sequence_states_must_be_unique(self):
        self.assertEqual(
            audit_quadrature_samples(
                [(0, 0), (1, 1)], positive_state_sequence=(0, 1, 1, 2)
            ).reason,
            "positive_sequence_states_must_be_unique",
        )

    def test_positive_sequence_must_be_gray_cycle(self):
        self.assertEqual(
            audit_quadrature_samples(
                [(0, 0), (1, 1)], positive_state_sequence=(0, 3, 1, 2)
            ).reason,
            "positive_sequence_is_not_a_gray_cycle",
        )

    def test_sample_limit_is_enforced(self):
        samples = [(index, 0) for index in range(100_001)]
        self.assertEqual(
            audit_quadrature_samples(samples).reason,
            "sample_limit_exceeded",
        )


if __name__ == "__main__":
    unittest.main()
