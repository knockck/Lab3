import tempfile
import unittest
from pathlib import Path

from schedule import Stage, load_plan, profile, save_plan


class ScheduleTests(unittest.TestCase):
    def test_profile_includes_ramps_and_holds(self):
        stages = [Stage(120, 100, 15), Stage(220, 100, 15)]
        self.assertEqual(profile(stages), [
            (0, 20), (60, 120), (75, 120), (135, 220), (150, 220),
        ])

    def test_empty_plan_starts_at_room_temperature(self):
        self.assertEqual(profile([]), [(0, 20)])

    def test_zero_hold_and_fractional_ramp(self):
        self.assertEqual(profile([Stage(21, 120, 0)]), [(0, 20), (0.5, 21)])

    def test_invalid_stages_are_rejected(self):
        for stage in [Stage(20, 1, 0), Stage(1601, 1, 0), Stage(21, 0, 0),
                      Stage(21, 601, 0), Stage(21, 1, -1), Stage(21, 1, 601),
                      Stage(21, True, 0), Stage(21, 1.5, 0)]:
            with self.subTest(stage=stage), self.assertRaises(ValueError):
                profile([stage])
        with self.assertRaises(ValueError):
            profile([Stage(100, 1, 0), Stage(95, 1, 0)])

    def test_save_and_open_preserve_stages(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "план.json"
            stages = [Stage(1600, 600, 600)]
            save_plan(path, stages)
            self.assertEqual(load_plan(path), stages)

    def test_rejects_bad_files(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.json"
            for data in ["{", "{}", "[null]", '[{"target":20}]',
                         '[{"target":21,"rate":0,"hold":0}]']:
                path.write_text(data, encoding="utf-8")
                with self.subTest(data=data), self.assertRaises(ValueError):
                    load_plan(path)

    def test_failed_validation_preserves_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "saved.json"
            save_plan(path, [])
            with self.assertRaises(ValueError):
                save_plan(path, [Stage(0, 0, 0)])
            self.assertEqual(load_plan(path), [])


if __name__ == "__main__":
    unittest.main()

