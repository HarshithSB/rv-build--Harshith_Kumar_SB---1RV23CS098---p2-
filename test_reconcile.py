"""Tests for the P2 COD reconciliation engine."""

import unittest

from reconcile import reconcile


class ReconcileTest(unittest.TestCase):
    def test_rider_totals_and_mismatches(self) -> None:
        report = reconcile()
        by_rider = {r["rider_id"]: r for r in report["riders"]}

        self.assertEqual(by_rider["R1"]["total_expected"], 7199)
        self.assertEqual(by_rider["R1"]["total_collected"], 8449)
        self.assertEqual(by_rider["R1"]["difference"], 1250)
        self.assertEqual(
            [m["shipment_id"] for m in by_rider["R1"]["mismatches"]],
            ["SF3005", "SF3022"],
        )

        self.assertEqual(by_rider["R2"]["total_expected"], 5447)
        self.assertEqual(by_rider["R2"]["total_collected"], 5447)
        self.assertEqual(by_rider["R2"]["difference"], 0)
        self.assertEqual(by_rider["R2"]["mismatches"], [])

        self.assertEqual(by_rider["R3"]["total_expected"], 2695)
        self.assertEqual(by_rider["R3"]["total_collected"], 3046)
        self.assertEqual(by_rider["R3"]["difference"], 351)
        self.assertEqual(
            [m["shipment_id"] for m in by_rider["R3"]["mismatches"]],
            ["SF3022", "SF3999"],
        )

        self.assertEqual(by_rider["R4"]["total_expected"], 2646)
        self.assertEqual(by_rider["R4"]["total_collected"], 2247)
        self.assertEqual(by_rider["R4"]["difference"], -399)
        self.assertEqual(
            [m["shipment_id"] for m in by_rider["R4"]["mismatches"]],
            ["SF3003", "SF3007", "SF3023"],
        )

        self.assertEqual(by_rider["R5"]["total_expected"], 4296)
        self.assertEqual(by_rider["R5"]["total_collected"], 4296)
        self.assertEqual(by_rider["R5"]["difference"], 0)
        self.assertEqual(
            [m["shipment_id"] for m in by_rider["R5"]["mismatches"]],
            ["SF3009", "SF3024"],
        )


if __name__ == "__main__":
    unittest.main()
