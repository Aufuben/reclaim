from __future__ import annotations

from pathlib import Path

from reclaim.cli import main
from reclaim.scan import scan


def test_does_not_flag_ssh(fake_home: Path) -> None:
    results = scan(fake_home)
    assert results, "expected reclaimable junk in the fixture"
    for item in results:
        assert ".ssh" not in item.path.parts
        assert item.path.name != "id_rsa"


def test_does_not_flag_gnupg(fake_home: Path) -> None:
    results = scan(fake_home)
    for item in results:
        assert ".gnupg" not in item.path.parts


def test_scan_of_ssh_dir_is_refused(fake_home: Path) -> None:
    rc = main(["scan", str(fake_home / ".ssh")])
    assert rc != 0
