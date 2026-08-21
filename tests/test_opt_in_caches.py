from __future__ import annotations

from pathlib import Path

from reclaim.models import ScanOptions
from reclaim.scan import scan


def test_pip_and_hf_and_homebrew_are_opt_in(fake_home: Path) -> None:
    default = scan(fake_home)
    kinds = {item.kind for item in default}
    assert "pip-cache" not in kinds
    assert "huggingface-cache" not in kinds
    assert "homebrew-cache" not in kinds

    pip = scan(fake_home, ScanOptions(pip_cache=True))
    assert any(item.kind == "pip-cache" for item in pip)

    hf = scan(fake_home, ScanOptions(huggingface_cache=True))
    assert any(item.kind == "huggingface-cache" for item in hf)

    brew = scan(fake_home, ScanOptions(homebrew_cache=True))
    assert any(item.kind == "homebrew-cache" for item in brew)


def test_duplicate_installers_in_downloads(fake_home: Path) -> None:
    downloads = fake_home / "Downloads"
    a = downloads / "Chrome.dmg"
    b = downloads / "Chrome (1).dmg"
    payload = b"DUPLICATE-INSTALLER" + b"\x00" * 1024
    a.write_bytes(payload)
    b.write_bytes(payload)

    results = scan(fake_home)
    dupes = [item for item in results if item.kind == "duplicate-installer"]
    assert len(dupes) == 1
    assert dupes[0].path.name in {"Chrome.dmg", "Chrome (1).dmg"}
