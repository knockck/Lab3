import tempfile
import unittest
from pathlib import Path
from subprocess import run

from video import Edit, inspect_clip, preview_frame, export_args


SAMPLE = Path(__file__).parent / "examples" / "orbit.mp4"


class VideoTests(unittest.TestCase):
    def test_comma_and_interval(self):
        edit = Edit.parse("1,25", "4", "90° вправо", True, 6)
        self.assertEqual(edit.length, 2.75)

    def test_invalid_ranges(self):
        for start, end in [("", "1"), ("nan", "2"), ("-1", "3"),
                           ("2", "2"), ("3", "2"), ("1", "6.1"),
                           ("0", "inf")]:
            with self.subTest(start=start, end=end), self.assertRaises(
                    ValueError):
                Edit.parse(start, end, "Без поворота", False, 6)

    def test_source_metadata(self):
        clip = inspect_clip(SAMPLE)
        self.assertEqual((clip.width, clip.height, clip.duration),
                         (640, 360, 6.0))

    def test_frame_is_png(self):
        frame = preview_frame(SAMPLE, 2, "Без поворота")
        self.assertTrue(frame.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_end_of_timeline_shows_last_frame(self):
        frame = preview_frame(SAMPLE, 6, "Без поворота", duration=6)
        self.assertTrue(frame.startswith(b"\x89PNG"))

    def test_export_rotates_trims_and_mutes(self):
        edit = Edit.parse("1", "4", "90° вправо", True, 6)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "фрагмент.mp4"
            run(export_args(SAMPLE, output, edit), check=True)
            clip = inspect_clip(output)
            self.assertEqual((clip.width, clip.height), (360, 640))
            self.assertAlmostEqual(clip.duration, 3, places=2)
            self.assertFalse(clip.audio)

    def test_export_keeps_sound(self):
        edit = Edit.parse("0", "1", "Без поворота", False, 6)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "sound.mp4"
            run(export_args(SAMPLE, output, edit), check=True)
            self.assertTrue(inspect_clip(output).audio)
