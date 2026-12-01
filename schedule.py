"""Температурный профиль учебной программы обжига."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile

START = 20


@dataclass(frozen=True)
class Stage:
    target: int
    rate: int
    hold: int

    def validate(self, previous: int) -> None:
        for value, low, high, label in (
            (self.target, previous + 1, 1600, "Целевая температура"),
            (self.rate, 1, 600, "Скорость"),
            (self.hold, 0, 600, "Выдержка"),
        ):
            # JSON допускает true и false, а bool в Python наследуется от int.
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"{label}: введите целое от {low} до {high}.")


def profile(stages: list[Stage]) -> list[tuple[float, int]]:
    """Узлы ломаной (минуты от начала, °C), включая начало программы."""
    points = [(0.0, START)]
    for stage in stages:
        minutes, previous = points[-1]
        stage.validate(previous)
        minutes += 60 * (stage.target - previous) / stage.rate
        points.append((minutes, stage.target))
        if stage.hold:
            points.append((minutes + stage.hold, stage.target))
    return points


def load_plan(path: Path) -> list[Stage]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, list):
        raise ValueError("Ожидается список этапов в формате JSON.")
    stages = []
    for index, row in enumerate(data, start=1):
        if not isinstance(row, dict) or set(row) != {"target", "rate", "hold"}:
            raise ValueError(f"Этап {index}: нужны поля target, rate и hold.")
        stages.append(Stage(**row))
    profile(stages)
    return stages


def save_plan(path: Path, stages: list[Stage]) -> None:
    profile(stages)
    # Замена после закрытия временного файла сохраняет старую версию при сбое.
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                delete=False) as stream:
            temporary = Path(stream.name)
            json.dump([asdict(s) for s in stages], stream, indent=2)
            stream.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

