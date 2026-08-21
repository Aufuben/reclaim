from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path

from reclaim.models import Candidate, ScanOptions
from reclaim.rules import dir_kind, is_installer_file, reason_for, under_downloads
from reclaim.safety import (
    assert_scan_allowed,
    resolve_path,
    should_skip_walking,
)
from reclaim.sizes import last_used_timestamp, path_size, reclaim_score


def _candidate(
    path: Path,
    kind: str,
    now: float,
    last_used: float | None = None,
) -> Candidate:
    if last_used is None:
        last_used = last_used_timestamp(path)
    size_bytes = path_size(path)
    return Candidate(
        path=path,
        kind=kind,
        size_bytes=size_bytes,
        last_used=last_used,
        score=reclaim_score(size_bytes, last_used, now=now),
        reason=reason_for(kind),
    )


def _file_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str | None:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            while True:
                chunk = handle.read(chunk_size)
                if not chunk:
                    break
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def _opt_in_cache_dirs(root: Path, options: ScanOptions) -> list[tuple[Path, str]]:
    extra: list[tuple[Path, str]] = []
    if options.pip_cache:
        extra.append((root / ".cache" / "pip", "pip-cache"))
    if options.huggingface_cache:
        extra.append((root / ".cache" / "huggingface", "huggingface-cache"))
    if options.homebrew_cache:
        extra.append((root / "Library" / "Caches" / "Homebrew", "homebrew-cache"))
    return extra


def _classify_installers(
    files: list[Path],
    options: ScanOptions,
    now: float,
) -> list[Candidate]:
    if not files:
        return []

    # Snapshot atime/mtime *before* hashing. Reading contents updates atime on
    # Linux (including GitHub Actions), which would make old installers look new.
    timed = [(path, last_used_timestamp(path)) for path in files]

    hashed: list[tuple[Path, str | None, float]] = []
    for path, last_used in timed:
        hashed.append((path, _file_sha256(path), last_used))

    by_hash: dict[str, list[tuple[Path, float]]] = {}
    for path, digest, last_used in hashed:
        if not digest:
            continue
        by_hash.setdefault(digest, []).append((path, last_used))

    duplicate_paths: set[Path] = set()
    for group in by_hash.values():
        if len(group) < 2:
            continue
        newest = max(group, key=lambda item: (item[1], item[0].name))
        for path, _last_used in group:
            if path != newest[0]:
                duplicate_paths.add(path)

    out: list[Candidate] = []
    seen: set[Path] = set()
    for path, last_used in timed:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        if path in duplicate_paths:
            out.append(
                _candidate(path, "duplicate-installer", now, last_used=last_used)
            )
            continue
        age_days = (now - last_used) / 86400.0
        if age_days >= options.older_than_days:
            out.append(_candidate(path, "old-installer", now, last_used=last_used))
    return out


def scan(
    root: Path | str,
    options: ScanOptions | None = None,
    quarantine: Path | str | None = None,
) -> list[Candidate]:
    options = options or ScanOptions()
    scan_root = assert_scan_allowed(Path(root))
    if not scan_root.exists():
        raise FileNotFoundError(f"scan path does not exist: {scan_root}")

    quarantine_path = resolve_path(Path(quarantine)) if quarantine is not None else None
    now = time.time()
    dir_hits: list[Candidate] = []
    installer_files: list[Path] = []
    seen_dirs: set[Path] = set()

    if scan_root.is_file():
        if is_installer_file(scan_root) and under_downloads(scan_root, scan_root.parent):
            return _classify_installers([scan_root], options, now)
        return []

    for dirpath, dirnames, filenames in os.walk(scan_root, topdown=True, followlinks=False):
        current = Path(dirpath)
        keep: list[str] = []
        for name in dirnames:
            child = current / name
            if child.is_symlink():
                continue
            if should_skip_walking(child, scan_root, quarantine_path):
                continue
            kind = dir_kind(child, options)
            if kind:
                resolved = resolve_path(child)
                if resolved not in seen_dirs:
                    seen_dirs.add(resolved)
                    dir_hits.append(_candidate(child, kind, now))
                continue
            keep.append(name)
        dirnames[:] = keep

        for name in filenames:
            child = current / name
            if child.is_symlink():
                continue
            if is_installer_file(child) and under_downloads(child, scan_root):
                installer_files.append(child)

    results = list(dir_hits)
    results.extend(_classify_installers(installer_files, options, now))

    for extra_path, kind in _opt_in_cache_dirs(scan_root, options):
        if extra_path.is_dir() and not extra_path.is_symlink():
            resolved = resolve_path(extra_path)
            if resolved not in seen_dirs:
                seen_dirs.add(resolved)
                results.append(_candidate(extra_path, kind, now))

    results.sort(key=lambda item: (-item.score, str(item.path)))
    return results
