from __future__ import annotations

from pathlib import Path

import pytest

from reclaim.cli import build_parser, main
from reclaim.gui import (
    QUARANTINE_LABEL,
    SCAN_LABEL,
    absolute_display_path,
    default_quarantine_path,
    default_scan_path,
    run_gui_restore,
    run_gui_scan,
)


def test_cli_exposes_gui_subcommand() -> None:
    parser = build_parser()
    args = parser.parse_args(["gui"])
    assert args.command == "gui"


def test_scan_and_restore_cli_still_parse() -> None:
    parser = build_parser()
    scan_args = parser.parse_args(["scan", "/tmp/example"])
    assert scan_args.command == "scan"
    assert scan_args.apply is False
    assert scan_args.quarantine is None
    restore_args = parser.parse_args(["restore", "/tmp/quarantine"])
    assert restore_args.command == "restore"
    assert restore_args.quarantine == Path("/tmp/quarantine")


def test_gui_labels_name_input_and_output() -> None:
    assert SCAN_LABEL == "扫描路径（输入）"
    assert QUARANTINE_LABEL == "隔离目录（输出）"


def test_absolute_display_path_empty() -> None:
    assert absolute_display_path("") == ""
    assert absolute_display_path("   ") == ""


def test_absolute_display_path_resolves_relative(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    target = tmp_path / "inbox"
    target.mkdir()
    shown = absolute_display_path("inbox")
    assert Path(shown).is_absolute()
    assert shown == str(target.resolve())


def test_absolute_display_path_expands_user(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    shown = absolute_display_path("~/quarantine")
    assert Path(shown).is_absolute()
    assert shown == str((tmp_path / "quarantine").resolve())


def test_default_paths_are_absolute() -> None:
    scan = default_scan_path()
    quarantine = default_quarantine_path()
    assert Path(scan).is_absolute()
    assert Path(quarantine).is_absolute()
    assert Path(quarantine).name == ".reclaim-quarantine"


def test_gui_scan_is_dry_run_by_default(fake_home: Path, tmp_path: Path) -> None:
    nm = fake_home / "code" / "app" / "node_modules"
    dmg = fake_home / "Downloads" / "OldInstaller.dmg"
    quarantine = tmp_path / "quarantine"

    result = run_gui_scan(str(fake_home), str(quarantine))

    assert result.ok
    assert result.dry_run is True
    assert result.moved == 0
    assert Path(result.scan_path).is_absolute()
    assert result.scan_path == str(fake_home.resolve())
    assert Path(result.quarantine_path).is_absolute()
    assert result.quarantine_path == str(quarantine.resolve())
    assert nm.is_dir()
    assert dmg.is_file()
    assert list(quarantine.rglob("manifest.json")) == []
    assert any(item.path.name == "node_modules" for item in result.items)


def test_gui_apply_is_explicit(fake_home: Path, tmp_path: Path) -> None:
    nm = fake_home / "code" / "app" / "node_modules"
    quarantine = tmp_path / "quarantine"

    preview = run_gui_scan(str(fake_home), str(quarantine), apply=False)
    assert preview.dry_run is True
    assert nm.is_dir()

    applied = run_gui_scan(str(fake_home), str(quarantine), apply=True)
    assert applied.ok
    assert applied.dry_run is False
    assert applied.moved >= 1
    assert not nm.exists()
    assert (quarantine / "manifest.json").is_file()


def test_gui_apply_requires_quarantine(fake_home: Path) -> None:
    nm = fake_home / "code" / "app" / "node_modules"
    result = run_gui_scan(str(fake_home), "", apply=True)
    assert not result.ok
    assert result.dry_run is False
    assert nm.is_dir()


def test_gui_restore_uses_quarantine_path(fake_home: Path, tmp_path: Path) -> None:
    quarantine = tmp_path / "quarantine"
    nm = fake_home / "code" / "app" / "node_modules"

    applied = run_gui_scan(str(fake_home), str(quarantine), apply=True)
    assert applied.ok
    assert not nm.exists()

    restored = run_gui_restore(str(quarantine))
    assert restored.ok
    assert Path(restored.quarantine_path).is_absolute()
    assert restored.quarantine_path == str(quarantine.resolve())
    assert restored.restored >= 1
    assert nm.is_dir()


def test_cli_scan_dry_run_still_default(fake_home: Path) -> None:
    nm = fake_home / "code" / "app" / "node_modules"
    rc = main(["scan", str(fake_home)])
    assert rc == 0
    assert nm.is_dir()


def _tk_window_available() -> bool:
    try:
        import tkinter as tk
    except ImportError:
        return False
    try:
        root = tk.Tk()
        root.withdraw()
        root.destroy()
    except tk.TclError:
        return False
    return True


@pytest.mark.skipif(not _tk_window_available(), reason="no tkinter display")
def test_gui_window_shows_absolute_input_output_paths() -> None:
    import tkinter as tk

    from reclaim.gui import ReclaimApp

    root = tk.Tk()
    root.withdraw()
    try:
        app = ReclaimApp(root)
        assert app.scan_label_text() == SCAN_LABEL
        assert app.quarantine_label_text() == QUARANTINE_LABEL
        assert Path(app.displayed_scan_path()).is_absolute()
        assert Path(app.displayed_quarantine_path()).is_absolute()
        assert app.apply_requested() is False
    finally:
        root.destroy()
