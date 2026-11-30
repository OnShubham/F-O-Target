import unittest

from app.services.trigger import check_trigger


class TriggerTests(unittest.TestCase):
    def test_lower_and_upper_hits(self) -> None:
        row = {"valid": True, "lower_1": 100.0, "upper_1": 120.0}
        self.assertEqual(
            check_trigger({**row, "today_close": 100.5}, 0.5)["hit_boundary"],
            "Lower 1",
        )
        self.assertEqual(
            check_trigger({**row, "today_close": 119.5}, 0.5)["hit_boundary"],
            "Upper 1",
        )
        self.assertFalse(check_trigger({**row, "today_close": 110.0}, 0.5)["trigger_hit"])

    def test_unavailable_price_cannot_hit(self) -> None:
        self.assertFalse(check_trigger({"valid": False}, 0.5)["trigger_hit"])


if __name__ == "__main__":
    unittest.main()
