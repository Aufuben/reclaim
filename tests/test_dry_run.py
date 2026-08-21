from __future__ import annotations

from pathlib import Path

from reclaim.cli import main
from reclaim.scan import scan


def test_scan_api_does_not_move(fake_home: Path) -> None:
    nm = fake_home / "code" / "app" / "node_modules"
    dmg = fake_home / "Downloads" / "OldInstaller.dmg"
    assert nm.is_dir()
    assert dmg.is_file()

    scan(fake_home)

    assert nm.is_dir()
    assert dmg.is_file()


def test_cli_dry_run_default_does_not_move(fake_home: Path) -> None:
    nm = fake_home / "code" / "app" / "node_modules"
    dmg = fake_home / "Downloads" / "OldInstaller.dmg"

    rc = main(["scan", str(fake_home)])
    assert rc == 0
    assert nm.is_dir()
    assert dmg.is_file()
    assert list(fake_home.rglob("manifest.json")) == []
