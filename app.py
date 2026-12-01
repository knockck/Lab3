"""Графический видеоредактор одного клипа. Запуск: python app.py."""

import subprocess
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from video import (
    HIDDEN, ROTATIONS, Edit, export_args, inspect_clip, preview_frame,
)

SAMPLE = Path(__file__).parent / "examples" / "orbit.mp4"
PAPER, INK, CANVAS = "#f3f5f2", "#193e3c", "#152b35"


class Editor:
    def __init__(self, root):
        self.root = root
        self.clip = self.process = self.photo = None
        self.pending_preview = None
        self.position = tk.DoubleVar(value=0)
        self.start, self.end = tk.StringVar(), tk.StringVar()
        self.rotation = tk.StringVar(value="Без поворота")
        self.mute = tk.BooleanVar()
        self.status = tk.StringVar(value="Откройте видео через меню «Файл».")
        self.info = tk.StringVar(value="Видео не открыто")
        self.stamp = tk.StringVar(value="Позиция кадра: 0.000 с")
        root.title("Монтаж клипа")
        root.geometry("920x520")
        root.minsize(820, 470)
        root.configure(bg=PAPER)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.make_menu()

        body = tk.Frame(root, bg=PAPER, padx=20, pady=14)
        body.pack(expand=True, fill="both")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(2, weight=1)
        tk.Label(body, text="Монтаж клипа", font=("TkDefaultFont", 23, "bold"),
                 bg=PAPER, fg=INK).grid(row=0, column=0, sticky="w")
        self.open_button = ttk.Button(body, text="Открыть видео…",
                                      command=self.open_file)
        self.open_button.grid(row=0, column=1, sticky="e")
        tk.Label(body, textvariable=self.info, anchor="w", bg=INK, fg="white",
                 padx=10, pady=6).grid(
                     row=1, columnspan=2, sticky="ew", pady=(6, 12))
        self.viewer = tk.Label(body, text="Предпросмотр кадра", bg=CANVAS,
                               fg="white", width=1, height=1)
        self.viewer.grid(row=2, column=0, sticky="nsew", padx=(0, 15))
        tk.Label(body, textvariable=self.stamp, bg=PAPER, fg=INK).grid(
            row=3, column=0, sticky="w", pady=(5, 0))
        self.slider = ttk.Scale(body, from_=0, to=1, variable=self.position,
                                command=self.move_cursor)
        self.slider.grid(row=4, column=0, sticky="ew", padx=(0, 15))
        self.panel = ttk.LabelFrame(body, text="Фрагмент", padding=14)
        self.panel.grid(row=2, column=1, rowspan=3, sticky="ns")
        for index, (title, var) in enumerate((
                ("Начало, с", self.start), ("Конец, с", self.end))):
            ttk.Label(self.panel, text=title).grid(row=index, sticky="w")
            ttk.Entry(self.panel, textvariable=var, width=11).grid(
                row=index, column=1, sticky="ew", padx=(8, 0), pady=5)
        ttk.Label(self.panel, text="Поворот").grid(row=2, sticky="w")
        self.angles = ttk.Combobox(self.panel, state="readonly", width=13,
                                   textvariable=self.rotation,
                                   values=list(ROTATIONS))
        self.angles.grid(row=2, column=1, padx=(8, 0), pady=5)
        self.angles.bind("<<ComboboxSelected>>", lambda _: self.show_frame())
        ttk.Checkbutton(self.panel, text="Отключить звук",
                        variable=self.mute).grid(row=3, columnspan=2,
                                                 sticky="w", pady=8)
        self.export_button = ttk.Button(self.panel, text="Экспорт…",
                                        command=self.export_dialog)
        self.export_button.grid(row=4, columnspan=2, sticky="ew", pady=6)
        self.progress = ttk.Progressbar(self.panel, mode="indeterminate")
        self.progress.grid(row=5, columnspan=2, sticky="ew", pady=4)
        self.progress.grid_remove()
        tk.Label(body, textvariable=self.status, anchor="w", bg=PAPER, fg=INK,
                 wraplength=760).grid(row=5, columnspan=2, sticky="ew", pady=5)
        self.controls()

    def make_menu(self):
        menu = tk.Menu(self.root)
        self.files = tk.Menu(menu, tearoff=False)
        self.files.add_command(label="Открыть видео…", command=self.open_file)
        self.files.add_command(label="Открыть учебный клип",
                               command=lambda: self.load(SAMPLE))
        self.files.add_command(label="Экспорт…", command=self.export_dialog)
        self.files.add_separator()
        self.files.add_command(label="Выход", command=self.close)
        menu.add_cascade(label="Файл", menu=self.files)
        view = tk.Menu(menu, tearoff=False)
        for size in ("820x470", "920x520", "1120x680"):
            view.add_command(label=size.replace("x", " × "),
                             command=lambda s=size: self.root.geometry(s))
        menu.add_cascade(label="Вид", menu=view)
        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(label="О программе", command=lambda:
                              messagebox.showinfo(
                                  "О программе", "Выберите видео, задайте "
                                  "границы фрагмента и экспортируйте MP4.",
                                  parent=self.root))
        menu.add_cascade(label="Справка", menu=help_menu)
        self.root.configure(menu=menu)

    def controls(self):
        busy = self.process is not None
        ready = self.clip is not None and not busy
        self.open_button.state(["disabled"] if busy else ["!disabled"])
        self.slider.state(["!disabled"] if ready else ["disabled"])
        for widget in self.panel.winfo_children():
            widget.state(["!disabled"] if ready else ["disabled"])
        for index in (0, 1):
            self.files.entryconfigure(index, state="disabled" if busy
                                      else "normal")
        self.files.entryconfigure(2, state="normal" if ready else "disabled")

    def open_file(self):
        path = filedialog.askopenfilename(parent=self.root, filetypes=[
            ("Видео", "*.mp4 *.mov *.mkv *.avi *.webm"), ("Все файлы", "*.*")])
        if path:
            self.load(Path(path))

    def load(self, path):
        # Открытие меняет редактор только после успешного чтения первого кадра.
        try:
            clip = inspect_clip(path)
            photo = tk.PhotoImage(data=preview_frame(path, 0, "Без поворота"))
        except (ValueError, OSError, tk.TclError) as exc:
            self.error("Ошибка открытия", exc)
            return
        self.clip = clip
        self.photo = photo
        self.viewer.configure(image=photo, text="")
        self.info.set(f"{path.name}    •    {clip.width} × {clip.height}    •"
                      f"    {clip.duration:g} с")
        self.start.set("0")
        self.end.set(str(clip.duration))
        self.position.set(0)
        self.stamp.set("Позиция кадра: 0.000 с")
        self.rotation.set("Без поворота")
        self.mute.set(False)
        self.slider.configure(to=clip.duration)
        self.status.set("Кадр загружен.")
        self.controls()

    def error(self, title, exc):
        self.status.set(title + ".")
        messagebox.showerror(title, str(exc), parent=self.root)

    def move_cursor(self, value):
        self.stamp.set(f"Позиция кадра: {float(value):.3f} с")
        # Декодируем кадр после паузы в движении ползунка.
        if self.pending_preview is not None:
            self.root.after_cancel(self.pending_preview)
        self.pending_preview = self.root.after(220, self.show_frame)

    def show_frame(self):
        if self.pending_preview is not None:
            self.root.after_cancel(self.pending_preview)
            self.pending_preview = None
        if not self.clip or self.process is not None:
            return
        try:
            data = preview_frame(self.clip.path, self.position.get(),
                                 self.rotation.get(), self.clip.duration)
            photo = tk.PhotoImage(data=data)
        except (ValueError, OSError, tk.TclError) as exc:
            self.photo = None
            self.viewer.configure(image="", text="Кадр недоступен")
            self.status.set(str(exc))
            return
        self.photo = photo
        self.viewer.configure(image=photo, text="")
        self.status.set("Кадр загружен.")

    def export_dialog(self):
        if not self.clip or self.process is not None:
            return
        try:
            edit = Edit.parse(self.start.get(), self.end.get(),
                              self.rotation.get(), self.mute.get(),
                              self.clip.duration)
        except ValueError as exc:
            self.error("Проверьте границы фрагмента", exc)
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("Экспорт фрагмента")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        form = ttk.Frame(dialog, padding=18)
        form.pack()
        ttk.Label(form, text="Параметры экспорта",
                  font=("TkDefaultFont", 14, "bold")).pack(anchor="w")
        ttk.Label(form, text=f"От {edit.start:.3f} до {edit.end:.3f} с  •  "
                  f"Длина {edit.length:.3f} с").pack(anchor="w", pady=(8, 3))
        sound = ("Без звука" if edit.mute or not self.clip.audio
                 else "Со звуком")
        ttk.Label(form, text=f"{edit.rotation}  •  {sound}  •  MP4 / H.264"
                  ).pack(anchor="w")
        buttons = ttk.Frame(form)
        buttons.pack(anchor="e", pady=(16, 0))

        def save():
            path = filedialog.asksaveasfilename(
                parent=dialog, defaultextension=".mp4",
                initialfile=self.clip.path.stem + "-edit.mp4",
                filetypes=[("Видео MP4", "*.mp4")])
            if path:
                dialog.destroy()
                self.begin_export(edit, Path(path))

        ttk.Button(buttons, text="Отмена", command=dialog.destroy).pack(
            side="left", padx=4)
        ttk.Button(buttons, text="Сохранить MP4…", command=save).pack(
            side="left")
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        dialog.grab_set()

    def begin_export(self, edit, output):
        self.temp = self.log = None
        try:
            if output.suffix.lower() != ".mp4":
                raise ValueError("Укажите расширение .mp4 для результата.")
            if output.exists() and output.samefile(self.clip.path):
                raise ValueError("Выберите файл, отличный от исходного видео.")
            with tempfile.NamedTemporaryFile(dir=output.parent, suffix=".mp4",
                                             delete=False) as tmp:
                self.temp = Path(tmp.name)
            self.log = tempfile.TemporaryFile()
            self.process = subprocess.Popen(
                export_args(self.clip.path, self.temp, edit),
                stdout=subprocess.DEVNULL, stderr=self.log,
                creationflags=HIDDEN)
        except (ValueError, OSError) as exc:
            self.cleanup()
            self.error("Ошибка экспорта", exc)
            return
        self.output = output
        self.controls()
        self.progress.grid()
        self.progress.start()
        self.status.set("Идёт экспорт…")
        self.root.after(100, self.check_export)

    def check_export(self):
        if self.process.poll() is None:
            self.root.after(100, self.check_export)
            return
        try:
            if self.process.returncode:
                self.log.seek(0)
                detail = self.log.read().decode("utf-8", "replace")
                raise ValueError(detail[-500:] or "Ошибка кодирования видео.")
            # Для интервала короче кадра FFmpeg может записать пустой MP4.
            inspect_clip(self.temp)
            self.temp.replace(self.output)
            self.status.set(f"Сохранено: {self.output.name}")
        except (ValueError, OSError) as exc:
            self.error("Ошибка экспорта", exc)
        finally:
            self.cleanup()
            self.process = None
            self.progress.stop()
            self.progress.grid_remove()
            self.controls()

    def cleanup(self):
        if self.log is not None:
            self.log.close()
        if self.temp is not None:
            try:
                self.temp.unlink(missing_ok=True)
            except OSError as exc:
                self.error("Ошибка удаления временного файла", exc)

    def close(self):
        if self.process is not None:
            if not messagebox.askyesno("Идёт экспорт",
                                       "Прервать экспорт и закрыть окно?",
                                       parent=self.root):
                return
            self.process.kill()
            self.process.wait()
            self.cleanup()
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    Editor(window)
    window.mainloop()
