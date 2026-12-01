"""Модель монтажа, анализ медиафайла и команды FFmpeg."""

import json
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path

ROTATIONS = {"Без поворота": "", "90° вправо": "transpose=clock",
             "90° влево": "transpose=cclock", "180°": "hflip,vflip"}
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@dataclass(frozen=True)
class Clip:
    path: Path
    width: int
    height: int
    duration: float
    audio: bool


@dataclass(frozen=True)
class Edit:
    start: float
    end: float
    rotation: str
    mute: bool

    @property
    def length(self):
        return self.end - self.start

    @classmethod
    def parse(cls, start, end, rotation, mute, duration):
        try:
            a = float(start.strip().replace(",", "."))
            b = float(end.strip().replace(",", "."))
        except ValueError as exc:
            raise ValueError("Введите начало и конец в секундах.") from exc
        if not 0 <= a < b <= duration:
            raise ValueError(f"Нужно: 0 ≤ начало < конец ≤ {duration:g} с.")
        if rotation not in ROTATIONS:
            raise ValueError("Выберите угол поворота из списка.")
        return cls(a, b, rotation, mute)


def read_output(args, timeout):
    try:
        result = subprocess.run(args, capture_output=True, timeout=timeout,
                                creationflags=HIDDEN)
    except FileNotFoundError as exc:
        raise ValueError(f"Команда {args[0]} недоступна. "
                         "Установите FFmpeg и добавьте его в PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Превышено время ожидания обработки файла.") from exc
    if result.returncode:
        reason = result.stderr.decode("utf-8", "replace").strip()
        raise ValueError(reason[-500:] or "Ошибка чтения медиафайла.")
    return result.stdout


def inspect_clip(path: Path) -> Clip:
    args = ["ffprobe", "-v", "error", "-show_streams", "-show_format",
            "-of", "json", str(path.resolve())]
    data = json.loads(read_output(args, 10))
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    if video is None:
        raise ValueError("В файле нет видеодорожки.")
    duration = video.get("duration")
    if duration in (None, "N/A"):
        duration = data.get("format", {}).get("duration")
    try:
        seconds = float(duration)
        width, height = int(video["width"]), int(video["height"])
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError("Не удалось прочитать параметры видео.") from exc
    if not math.isfinite(seconds) or seconds <= 0 or min(width, height) <= 0:
        raise ValueError("Некорректная длительность или размер видео.")
    audio = any(s.get("codec_type") == "audio" for s in streams)
    return Clip(path.resolve(), width, height, seconds, audio)


def preview_frame(path, seconds, rotation, duration=None):
    filters = [ROTATIONS[rotation],
               "scale=480:270:force_original_aspect_ratio=decrease"]
    # Время конца клипа идёт сразу после последнего кадра.
    if duration is not None and seconds >= duration:
        seconds = max(0, duration - 1)
        filters.append("reverse")
    args = ["ffmpeg", "-nostdin", "-v", "error", "-ss", str(seconds),
            "-i", str(path.resolve()), "-map", "0:V:0", "-frames:v", "1",
            "-vf", ",".join(filter(None, filters)), "-f", "image2pipe",
            "-c:v", "png", "pipe:1"]
    data = read_output(args, 12)
    if not data and duration is not None and seconds > 0 and (
            "reverse" not in filters):
        return preview_frame(path, duration, rotation, duration)
    if not data:
        raise ValueError("В этой позиции нет кадра. Сдвиньте ползунок влево.")
    return data


def export_args(source, output, edit):
    # yuv420p требует чётных размеров. Дополнение сохраняет весь кадр.
    filters = [ROTATIONS[edit.rotation], "pad=ceil(iw/2)*2:ceil(ih/2)*2"]
    args = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-ss", str(edit.start), "-i", str(source.resolve()), "-t",
            str(edit.length), "-map", "0:V:0", "-vf",
            ",".join(filter(None, filters)), "-c:v", "libx264",
            "-preset", "veryfast", "-pix_fmt", "yuv420p"]
    if edit.mute:
        args.append("-an")
    else:
        args.extend(["-map", "0:a:0?", "-c:a", "aac"])
    return args + ["-movflags", "+faststart", "-f", "mp4", str(output)]
