import unittest

from robot_ot_resource_observation import (
    collect_resource_snapshot,
    parse_flat_key_value,
    parse_io_stat,
    parse_psi,
    parse_proc_io,
    parse_proc_status,
)


class ResourceObservationTests(unittest.TestCase):
    def test_proc_status_parses_memory_fields_and_missing_values(self):
        result = parse_proc_status("Name:\tpython\nVmRSS:\t120 kB\nVmHWM:\t150 kB\nRssAnon:\t80 kB\n")
        self.assertEqual(result["vm_rss_kb"], 120)
        self.assertEqual(result["vm_hwm_kb"], 150)
        self.assertEqual(result["rss_anon_kb"], 80)
        self.assertIsNone(result["vm_swap_kb"])

    def test_proc_io_parses_counters(self):
        result = parse_proc_io("rchar: 12\nwchar: 30\nsyscr: 2\nsyscw: 3\nread_bytes: 4\nwrite_bytes: 5\ncancelled_write_bytes: 0\n")
        self.assertEqual(result["read_bytes"], 4)
        self.assertEqual(result["write_bytes"], 5)
        self.assertEqual(result["read_syscalls"], 2)

    def test_psi_parses_some_and_full_windows(self):
        result = parse_psi("some avg10=0.10 avg60=0.20 avg300=0.30 total=1000\nfull avg10=0.01 avg60=0.02 avg300=0.03 total=100\n")
        self.assertAlmostEqual(result["some"]["avg10"], 0.10)
        self.assertEqual(result["some"]["total"], 1000)
        self.assertEqual(result["full"]["total"], 100)

    def test_flat_key_value_parser_ignores_invalid_rows(self):
        self.assertEqual(parse_flat_key_value("usage_usec 100\nnr_throttled 2\ninvalid x\n"), {
            "usage_usec": 100, "nr_throttled": 2})

    def test_io_stat_parses_devices_independently(self):
        result = parse_io_stat("8:0 rbytes=10 wbytes=20 rios=1\n8:16 rbytes=30 wbytes=40 rios=2\n")
        self.assertEqual(result["8:0"]["rbytes"], 10)
        self.assertEqual(result["8:16"]["wbytes"], 40)

    def test_collection_is_read_only_and_has_stable_top_level_shape(self):
        result = collect_resource_snapshot()
        self.assertEqual(set(result), {"source", "process", "system_psi", "cgroup_v2"})
        self.assertEqual(set(result["system_psi"]), {"cpu", "memory", "io"})
        self.assertIn("status", result["process"])
        self.assertIn("io", result["process"])


if __name__ == "__main__":
    unittest.main()
