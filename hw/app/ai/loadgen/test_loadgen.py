import unittest

from ai.loadgen.run_failover import failover_users, interval_counts
from ai.loadgen.run_loadgen import (capacity_from_levels, next_failure_count,
                                    nearest_rank, summarize_level, utc)


class LoadgenSummaryTests(unittest.TestCase):
    def test_nearest_rank_percentiles(self):
        values = list(range(1, 21))
        self.assertEqual(nearest_rank(values, .95), 19)
        self.assertEqual(nearest_rank(values, .05), 1)
        self.assertEqual(nearest_rank([], .95), 0)

    def test_measurement_window_and_metrics(self):
        start = 1_800_000_000.0
        rows = []
        for offset, ttft, speed, tokens in ((9, 100, 30, 4), (10, 100, 20, 5),
                                            (20, 200, 10, 7), (70, 500, 2, 8)):
            rows.append({"t_start": utc(start + offset), "status": 200, "error": None,
                         "stream_broken": False, "completion_tokens": tokens,
                         "ttft_ms": ttft, "speed_tps": speed})
        summary = summarize_level(rows, start, 2, 1, 2000, 15)
        self.assertEqual(summary["requests"], 2)  # includes +10, excludes +70
        self.assertEqual(summary["error_rate_pct"], 0)
        self.assertEqual(summary["ttft_p95_ms"], 200)
        self.assertEqual(summary["speed_p5_tps"], 10)
        self.assertEqual(summary["throughput_rps"], round(2 / 60, 3))
        self.assertEqual(summary["tokens_per_s"], round(12 / 60, 2))
        self.assertFalse(summary["pass"])

    def test_capacity_and_two_consecutive_failures(self):
        levels = [{"n": 1, "pass": True}, {"n": 2, "pass": False},
                  {"n": 4, "pass": True}, {"n": 8, "pass": False}]
        self.assertEqual(capacity_from_levels(levels), 4)
        self.assertEqual(failover_users(4), 2)
        self.assertEqual(failover_users(1), 1)
        failures = 0
        failures = next_failure_count(failures, False)
        self.assertEqual(failures, 1)
        failures = next_failure_count(failures, True)
        self.assertEqual(failures, 0)
        failures = next_failure_count(failures, False)
        failures = next_failure_count(failures, False)
        self.assertEqual(failures, 2)
        self.assertEqual(capacity_from_levels([{"n": 1, "pass": False}]), 0)


class FailoverTests(unittest.TestCase):
    def test_three_windows_count_errors_and_broken_streams(self):
        start = 1_800_000_000.0
        rows = [
            {"t_start": utc(start + 2), "status": 200, "error": None, "stream_broken": False},
            {"t_start": utc(start + 31), "status": 502, "error": "HTTP 502", "stream_broken": True},
            {"t_start": utc(start + 35), "status": 200, "error": "cut short", "stream_broken": True},
            {"t_start": utc(start + 41), "status": 200, "error": None, "stream_broken": False},
            {"t_start": utc(start + 89), "status": 200, "error": "timeout", "stream_broken": False},
        ]
        self.assertEqual(interval_counts(rows, start), {
            "errors_0_30": 0, "stream_broken_0_30": 0,
            "errors_30_40": 2, "stream_broken_30_40": 2,
            "errors_40_90": 1, "stream_broken_40_90": 0,
        })

    def test_request_open_at_stop_counts_in_second_window(self):
        start = 1_800_000_000.0
        rows = [
            {"t_start": utc(start + 29), "t_end": utc(start + 31), "status": 200,
             "error": "SSE ended before [DONE]", "stream_broken": True},
            {"t_start": utc(start + 28), "t_end": utc(start + 29), "status": 502,
             "error": "HTTP 502", "stream_broken": True},
        ]
        counts = interval_counts(rows, start, start + 30.05)
        self.assertEqual((counts["errors_0_30"], counts["errors_30_40"], counts["errors_40_90"]), (1, 1, 0))


if __name__ == "__main__":
    unittest.main()
