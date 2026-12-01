import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from app import SAMPLE, Editor
from video import Edit, inspect_clip


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Требуется экран: {exc}")
        self.addCleanup(self.root.destroy)
        self.app = Editor(self.root)
        self.root.update()
        self.assertIn("disabled", self.app.export_button.state())
        self.app.files.invoke(1)
        self.root.update()

    def test_bad_input_and_recovery(self):
        self.app.end.set("0")
        with patch("app.messagebox.showerror") as popup:
            self.app.export_button.invoke()
            popup.assert_called_once()
        self.app.end.set("3")
        self.app.export_button.invoke()
        self.root.update()
        self.assertEqual(self.root.grab_current().title(), "Экспорт фрагмента")

    def test_bad_file_preserves_clip_and_interval(self):
        self.app.start.set("1")
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / "bad.mp4"
            bad.write_bytes(b"bad")
            with patch("app.messagebox.showerror") as popup:
                self.app.load(bad)
                popup.assert_called_once()
        self.assertEqual(self.app.clip.path, SAMPLE.resolve())
        self.assertEqual(self.app.start.get(), "1")

    def test_menu_resize_and_seek(self):
        menu = self.root.nametowidget(self.root["menu"])
        view = self.root.nametowidget(menu.entrycget("Вид", "menu"))
        for index, size in enumerate(((820, 470), (920, 520), (1120, 680))):
            view.invoke(index)
            self.root.update()
            self.assertEqual((self.root.winfo_width(),
                              self.root.winfo_height()), size)
        self.app.position.set(2)
        self.app.rotation.set("90° вправо")
        self.app.show_frame()
        self.assertGreater(self.app.photo.height(), self.app.photo.width())

    def test_export_and_source_protection(self):
        edit = Edit(1, 4, "90° вправо", True)
        with patch("app.messagebox.showerror") as popup:
            self.app.begin_export(edit, SAMPLE)
            popup.assert_called_once()
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "result.mp4"
            self.app.begin_export(edit, output)
            self.assertIn("disabled", self.app.export_button.state())
            deadline = time.monotonic() + 30
            while self.app.process is not None and time.monotonic() < deadline:
                self.root.update()
                time.sleep(0.02)
            self.assertIsNone(self.app.process)
            clip = inspect_clip(output)
            self.assertEqual((clip.width, clip.height, clip.duration),
                             (360, 640, 3.0))
            self.assertFalse(clip.audio)
