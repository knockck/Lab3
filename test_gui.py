import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch

from app import DEMO, Planner


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Требуется графический экран: {exc}")
        self.addCleanup(self.root.destroy)
        self.app = Planner(self.root)
        self.root.update()

    def test_bad_input_then_correction_in_same_dialog(self):
        self.app.add_button.invoke()
        dialog = self.root.grab_current()
        fields = [w for w in descendants(dialog) if isinstance(w, ttk.Entry)]
        submit = next(w for w in descendants(dialog)
                      if isinstance(w, ttk.Button) and w["text"] == "Добавить")
        for value in ("буквы", "0", "100"):
            fields[1].delete(0, "end")
            fields[1].insert(0, value)
            submit.invoke()
            if value != "100":
                self.assertEqual(self.app.stages, DEMO)
                self.assertTrue(dialog.winfo_exists())
        self.assertEqual(self.app.stages[-1].target, 320)
        self.assertEqual(self.app.points[-1], (225, 320))

    def test_delete_and_resize_through_menu(self):
        self.app.tree.selection_set("1")
        self.root.update()
        self.app.remove_button.invoke()
        self.assertEqual(self.app.points[-1], (135, 220))
        menu = self.root.nametowidget(self.root["menu"])
        view = self.root.nametowidget(menu.entrycget("Вид", "menu"))
        sizes = ((640, 500), (800, 640), (1000, 740))
        for index, expected in enumerate(sizes):
            view.invoke(index)
            self.root.update()
            self.assertEqual((self.root.winfo_width(),
                              self.root.winfo_height()), expected)
            self.assertGreater(self.app.chart.winfo_height(), 90)

    def test_invalid_file_and_cancel_keep_work(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.json"
            path.write_text("{", encoding="utf-8")
            with patch("app.filedialog.askopenfilename", return_value=path), \
                    patch("app.messagebox.showerror") as error:
                self.app.open_file()
                error.assert_called_once()
        self.app.dirty = True
        with patch("app.messagebox.askyesnocancel", return_value=None):
            self.app.new()
        self.assertEqual(self.app.stages, DEMO)
        self.assertTrue(self.app.dirty)

    def test_save_and_open_through_interface(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "plan.json"
            with patch("app.filedialog.asksaveasfilename", return_value=path):
                self.assertTrue(self.app.save_as())
            self.app.new()
            self.assertFalse(self.app.stages)
            with patch("app.filedialog.askopenfilename", return_value=path):
                self.app.open_file()
            self.assertEqual(self.app.stages, DEMO)
