"""Редактор учебных программ обжига. Запуск: python app.py."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from schedule import START, Stage, load_plan, profile, save_plan

INK = "#183d3b"
ACCENT = "#a34625"
PAPER = "#f4f6f3"
DEMO = [Stage(120, 100, 15), Stage(220, 100, 15)]
FILE_TYPES = [("Программы обжига", "*.json"), ("Все файлы", "*.*")]


class Planner:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.stages = DEMO.copy()
        self.name = "Учебный пример"
        self.dirty = False
        root.minsize(640, 500)
        root.geometry("800x640")
        root.configure(bg=PAPER)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.make_menu()

        body = tk.Frame(root, bg=PAPER, padx=22, pady=14)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(3, weight=1)
        body.rowconfigure(6, weight=2)
        self.label(body, "План обжига", 24).grid(row=0, sticky="w")
        self.summary = tk.Label(body, bg=INK, fg="white", anchor="w",
                                font=("TkDefaultFont", 12), padx=14, pady=9)
        self.summary.grid(row=1, sticky="ew", pady=(8, 10))
        self.label(body, "Этапы программы", 13).grid(row=2, sticky="w")

        table = ttk.Frame(body)
        table.grid(row=3, sticky="nsew", pady=5)
        columns = ("number", "target", "rate", "hold")
        self.tree = ttk.Treeview(table, columns=columns, show="headings",
                                 selectmode="browse", height=3)
        labels = ("№", "Цель, °C", "Скорость, °C/ч", "Выдержка, мин")
        for key, label in zip(columns, labels):
            self.tree.heading(key, text=label)
            self.tree.column(key, width=54 if key == "number" else 140,
                             minwidth=40, anchor="center")
        scroll = ttk.Scrollbar(table, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        bar = tk.Frame(body, bg=PAPER)
        bar.grid(row=4, sticky="ew", pady=(0, 7))
        self.add_button = ttk.Button(bar, text="Добавить этап",
                                     command=self.add_stage)
        self.add_button.pack(side="left")
        self.remove_button = ttk.Button(bar, text="Удалить этап",
                                        command=self.remove)
        self.remove_button.pack(side="left", padx=6)
        self.tree.bind("<<TreeviewSelect>>", self.sync_buttons)
        self.label(body, "График температуры", 13).grid(row=5, sticky="w")
        self.chart = tk.Canvas(body, width=300, height=120, bg="white",
                               highlightthickness=0)
        self.chart.grid(row=6, sticky="nsew", pady=(5, 0))
        self.chart.bind("<Configure>", lambda _: self.draw_chart())
        self.refresh()

    @staticmethod
    def label(parent, text, size):
        return tk.Label(parent, text=text, bg=PAPER, fg=INK,
                        font=("TkDefaultFont", size, "bold"))

    def make_menu(self):
        menu = tk.Menu(self.root)
        files = tk.Menu(menu, tearoff=False)
        files.add_command(label="Новая программа", command=self.new)
        files.add_command(label="Открыть…", command=self.open_file)
        files.add_command(label="Сохранить как…", command=self.save_as)
        files.add_separator()
        files.add_command(label="Выход", command=self.close)
        menu.add_cascade(label="Файл", menu=files)
        view = tk.Menu(menu, tearoff=False)
        for size in ("640x500", "800x640", "1000x740"):
            view.add_command(label=size.replace("x", " × "),
                             command=lambda s=size: self.root.geometry(s))
        menu.add_cascade(label="Вид", menu=view)
        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(label="О программе", command=self.about)
        menu.add_cascade(label="Справка", menu=help_menu)
        self.root.configure(menu=menu)

    def about(self):
        messagebox.showinfo("О программе", "Учебный планировщик обжига.\n"
                            "Старт при 20 °C. Каждый этап задаёт нагрев "
                            "до новой температуры и время выдержки.",
                            parent=self.root)

    def refresh(self):
        self.points = profile(self.stages)
        elapsed, peak = self.points[-1]
        hours, minutes = divmod(int(elapsed + 0.5), 60)
        self.summary.configure(
            text=f"Этапов: {len(self.stages)}     •     Длительность: "
                 f"{hours} ч {minutes:02} мин     •     Пик: {peak} °C")
        marker = "*" if self.dirty else ""
        self.root.title(f"{marker}{self.name} — План обжига")
        self.tree.delete(*self.tree.get_children())
        for i, stage in enumerate(self.stages, 1):
            self.tree.insert("", "end", iid=str(i), values=(
                i, stage.target, stage.rate, stage.hold))
        self.sync_buttons()
        self.draw_chart()

    def sync_buttons(self, event=None):
        self.remove_button.state(
            ["!disabled"] if self.tree.selection() else ["disabled"])
        self.add_button.state(
            ["disabled"] if self.points[-1][1] == 1600 else ["!disabled"])

    def draw_chart(self):
        chart = self.chart
        chart.delete("all")
        right = chart.winfo_width() - 34
        bottom = chart.winfo_height() - 28
        left, top = 52, 23
        if right <= left or bottom <= top:
            return
        total, peak = self.points[-1]
        chart.create_text(8, 5, text="°C", anchor="nw", fill=INK)
        chart.create_text(right + 4, bottom, text="мин", anchor="w", fill=INK)
        for fraction in (0, 0.5, 1):
            y = bottom - (bottom - top) * fraction
            chart.create_line(left, y, right, y, fill="#d7e2de")
            chart.create_text(left - 5, y, text=f"{peak * fraction:g}",
                              anchor="e", fill=INK)
            if total or fraction == 0:
                x = left + (right - left) * fraction
                chart.create_text(x, bottom + 12,
                                  text=f"{total * fraction:.4g}", fill=INK)
        coords = []
        for minutes, temperature in self.points:
            x = left + (right - left) * minutes / (total or 1)
            y = bottom - (bottom - top) * temperature / peak
            coords.extend((x, y))
        if self.stages:
            chart.create_line(*coords, fill=ACCENT, width=3)
        for x, y in zip(coords[::2], coords[1::2]):
            chart.create_oval(x-3, y-3, x+3, y+3, fill=ACCENT, outline="")

    def add_stage(self):
        dialog = tk.Toplevel(self.root)
        dialog.withdraw()
        dialog.title("Добавить этап")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        form = ttk.Frame(dialog, padding=18)
        form.pack()
        previous = self.points[-1][1]
        ttk.Label(form, text=f"Начальная температура этапа: {previous} °C"
                  ).grid(row=0, columnspan=2, sticky="w", pady=(0, 10))
        fields = []
        for row, (label, value) in enumerate((
                ("Целевая температура, °C", min(previous + 100, 1600)),
                ("Скорость, °C/ч", 100), ("Выдержка, мин", 15)), 1):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w")
            entry = ttk.Entry(form, width=12)
            entry.grid(row=row, column=1, padx=(14, 0), pady=4)
            entry.insert(0, str(value))
            fields.append(entry)
        error = ttk.Label(form, foreground="#a02f20", wraplength=310)
        error.grid(row=4, columnspan=2, sticky="w", pady=6)

        def submit(event=None):
            try:
                numbers = [int(field.get().strip()) for field in fields]
            except ValueError:
                error.configure(text="Введите целые числа во всех трёх полях.")
                return
            stage = Stage(*numbers)
            try:
                stage.validate(previous)
            except ValueError as exc:
                error.configure(text=str(exc))
                return
            self.stages.append(stage)
            self.dirty = True
            self.refresh()
            self.tree.see(str(len(self.stages)))
            dialog.destroy()

        buttons = ttk.Frame(form)
        buttons.grid(row=5, columnspan=2, sticky="e")
        ttk.Button(buttons, text="Отмена", command=dialog.destroy).pack(
            side="left", padx=4)
        ttk.Button(buttons, text="Добавить", command=submit).pack(side="left")
        dialog.bind("<Return>", submit)
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        dialog.deiconify()
        dialog.wait_visibility()
        dialog.grab_set()
        fields[0].focus_set()
        fields[0].selection_range(0, "end")

    def remove(self):
        selected = self.tree.selection()
        if selected:
            del self.stages[int(selected[0]) - 1]
            self.dirty = True
            self.refresh()

    def allow_replace(self):
        if not self.dirty:
            return True
        choice = messagebox.askyesnocancel(
            "Несохранённые изменения", "Сохранить текущую программу?",
            parent=self.root)
        if choice is None:
            return False
        return not choice or self.save_as()

    def new(self):
        if self.allow_replace():
            self.stages = []
            self.name = "Новая программа"
            self.dirty = False
            self.refresh()

    def open_file(self):
        path = filedialog.askopenfilename(parent=self.root,
                                          filetypes=FILE_TYPES)
        if not path or not self.allow_replace():
            return
        try:
            candidate = load_plan(Path(path))
        except (OSError, ValueError, RecursionError) as exc:
            messagebox.showerror("Ошибка открытия", str(exc), parent=self.root)
            return
        self.stages = candidate
        self.name = Path(path).name
        self.dirty = False
        self.refresh()

    def save_as(self):
        path = filedialog.asksaveasfilename(
            parent=self.root, defaultextension=".json", filetypes=FILE_TYPES)
        if not path:
            return False
        try:
            save_plan(Path(path), self.stages)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Ошибка сохранения", str(exc),
                                 parent=self.root)
            return False
        self.name = Path(path).name
        self.dirty = False
        self.refresh()
        return True

    def close(self):
        if self.allow_replace():
            self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    Planner(window)
    window.mainloop()
