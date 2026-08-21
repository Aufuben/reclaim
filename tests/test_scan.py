from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from reclaim.models import ScanOptions
from reclaim.scan import scan


def test_fixture_is_not_real_home(fake_home: Path) -> None:
    assert fake_home.resolve() != Path.home().resolve()
    assert fake_home.name == "fake-home"


def test_detects_node_modules_and_old_dmg(fake_home: Path) -> None:
    results = scan(fake_home)
    names = {item.path.name for item in results}
    kinds = {item.kind for item in results}

    assert "node_modules" in names
    assert "OldInstaller.dmg" in names
    assert "node_modules" in kinds
    assert "old-installer" in kinds


def test_detects_venv_and_pycache(fake_home: Path) -> None:
    results = scan(fake_home)
    kinds = {item.kind for item in results}
    assert "venv" in kinds
    assert "pycache" in kinds


def test_recent_zip_is_not_flagged(fake_home: Path) -> None:
    results = scan(fake_home)
    names = {item.path.name for item in results}
    assert "fresh.zip" not in names


def test_rust_target_is_opt_in(fake_home: Path) -> None:
    default = scan(fake_home)
    assert all(item.kind != "rust-target" for item in default)

    opted = scan(fake_home, ScanOptions(include_target=True))
    assert any(item.kind == "rust-target" for item in opted)


def test_results_are_sorted_by_score(fake_home: Path) -> None:
    results = scan(fake_home)
    assert results
    scores = [item.score for item in results]
    assert scores == sorted(scores, reverse=True)
    assert all(item.size_bytes > 0 for item in results)


def test_human_size_on_candidates(fake_home: Path) -> None:
    results = scan(fake_home)
    dmg = next(item for item in results if item.path.name.endswith(".dmg"))
    assert "B" in dmg.human_size or "KB" in dmg.human_size or "MB" in dmg.human_size


def test_old_installer_still_flagged_when_hashing_touches_atime(
    fake_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from reclaim import scan as scan_mod

    original = scan_mod._file_sha256

    def hash_and_touch_atime(path: Path, chunk_size: int = 1024 * 1024) -> str | None:
        digest = original(path, chunk_size=chunk_size)
        st = path.stat()
        os.utime(path, (time.time(), st.st_mtime))
        return digest

    monkeypatch.setattr(scan_mod, "_file_sha256", hash_and_touch_atime)
    results = scan(fake_home)
    names = {item.path.name for item in results}
    assert "OldInstaller.dmg" in names
