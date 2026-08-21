from __future__ import annotations

import os
import time
from pathlib import Path


def human_size(num_bytes: int) -> str:
    value = float(max(num_bytes, 0))
    units = ("B", "KB", "MB", "GB", "TB", "PB")
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} B"
            if value >= 10:
                return f"{value:.1f} {unit}"
            return f"{value:.2f} {unit}"
        value /= 1024.0
    return f"{value:.1f} PB"


def human_age(age_seconds: float) -> str:
    age_seconds = max(age_seconds, 0.0)
    days = age_seconds / 86400.0
    if days >= 1:
        return f"{int(days)}d ago"
    hours = age_seconds / 3600.0
    if hours >= 1:
        return f"{int(hours)}h ago"
    minutes = age_seconds / 60.0
    if minutes >= 1:
        return f"{int(minutes)}m ago"
    return "just now"


def last_used_timestamp(path: Path) -> float:
    try:
        st = path.lstat()
    except OSError:
        return time.time()
    return max(st.st_atime, st.st_mtime)


def path_size(path: Path) -> int:
    try:
        if path.is_symlink():
            return 0
        if path.is_file():
            return path.stat().st_size
    except OSError:
        return 0

    total = 0
    for dirpath, dirnames, filenames in os.walk(path, topdown=True, followlinks=False):
        current = Path(dirpath)
        dirnames[:] = [
            name
            for name in dirnames
            if not (current / name).is_symlink()
        ]
        for name in filenames:
            file_path = current / name
            try:
                if file_path.is_symlink():
                    continue
                total += file_path.stat().st_size
            except OSError:
                continue
    return total


def reclaim_score(size_bytes: int, last_used: float, now: float | None = None) -> float:
    now = time.time() if now is None else now
    age_seconds = max(now - last_used, 1.0)
    return float(size_bytes) * age_seconds
