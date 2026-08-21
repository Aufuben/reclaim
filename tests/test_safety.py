from __future__ import annotations

from pathlib import Path

import pytest

from reclaim.cli import main
from reclaim.safety import DangerousPathError, is_dangerous_path
from reclaim.scan import scan


@pytest.mark.parametrize(
    "raw",
    ["/", "/System", "/usr", "/bin", "/System/Library", "/usr/bin", "/bin/sh"],
)
def test_is_dangerous_path(raw: str) -> None:
    assert is_dangerous_path(Path(raw))


def test_ordinary_paths_are_not_dangerous(tmp_path: Path, fake_home: Path) -> None:
    assert not is_dangerous_path(fake_home)
    assert not is_dangerous_path(tmp_path)
    assert not is_dangerous_path(Path("/Users"))
    assert not is_dangerous_path(Path("/opt"))


def test_scan_refuses_root() -> None:
    with pytest.raises(DangerousPathError):
        scan(Path("/"))


def test_cli_refuses_dangerous_scan_roots() -> None:
    for target in ("/", "/System", "/usr", "/bin"):
        rc = main(["scan", target])
        assert rc != 0


def test_cli_refuses_dangerous_quarantine(fake_home: Path) -> None:
    rc = main(
        [
            "scan",
            str(fake_home),
            "--apply",
            "--quarantine",
            "/",
        ]
    )
    assert rc != 0
    assert (fake_home / "code" / "app" / "node_modules").is_dir()


def test_does_not_flag_git_or_photos(fake_home: Path) -> None:
    from reclaim.scan import scan as do_scan

    results = do_scan(fake_home)
    for item in results:
        assert ".git" not in item.path.parts
        assert not any(part.endswith(".photoslibrary") for part in item.path.parts)
        assert "Library" not in item.path.parts
