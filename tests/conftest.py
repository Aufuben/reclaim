"""Shared fixtures. Tests MUST scan this fake home, never the real user home."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

OLD_SECONDS = 120 * 24 * 3600


def _touch_old(path: Path, seconds_ago: float = OLD_SECONDS) -> None:
    now = time.time()
    os.utime(path, (now - seconds_ago, now - seconds_ago))


@pytest.fixture
def fake_home(tmp_path: Path) -> Path:
    """A disposable tree that looks like a user home, isolated from the real one."""
    home = tmp_path / "fake-home"
    assert home.resolve() != Path.home().resolve()

    nm = home / "code" / "app" / "node_modules" / "left-pad"
    nm.mkdir(parents=True)
    (nm / "index.js").write_text("module.exports = 1;\n" + ("x" * 2048))

    downloads = home / "Downloads"
    downloads.mkdir()
    dmg = downloads / "OldInstaller.dmg"
    dmg.write_bytes(b"DMG" + b"\x00" * 4096)
    _touch_old(dmg)

    recent_zip = downloads / "fresh.zip"
    recent_zip.write_bytes(b"PK" + b"\x00" * 256)

    ssh = home / ".ssh"
    ssh.mkdir()
    key = ssh / "id_rsa"
    key.write_text("-----BEGIN FAKE KEY-----\nsecret\n")
    _touch_old(key)

    gnupg = home / ".gnupg"
    gnupg.mkdir()
    (gnupg / "pubring.kbx").write_bytes(b"gpg-data")

    git_objects = home / "code" / "app" / ".git" / "objects"
    git_objects.mkdir(parents=True)
    (git_objects / "pack.dat").write_bytes(b"GITPACK" + b"\x00" * 512)

    photos = home / "Pictures" / "Photo Library.photoslibrary" / "originals"
    photos.mkdir(parents=True)
    (photos / "IMG_0001.jpg").write_bytes(b"JPEG" + b"\x00" * 2048)

    pip = home / ".cache" / "pip" / "http-v2"
    pip.mkdir(parents=True)
    (pip / "bigwheel").write_bytes(b"\x00" * 8192)

    hf = home / ".cache" / "huggingface" / "hub"
    hf.mkdir(parents=True)
    (hf / "model.bin").write_bytes(b"\x00" * 8192)

    library = home / "Library"
    (library / "Application Support").mkdir(parents=True)
    (library / "Caches" / "Homebrew" / "downloads").mkdir(parents=True)
    (library / "Caches" / "Homebrew" / "downloads" / "cask-1.2.3").write_bytes(
        b"\x00" * 8192
    )

    venv = home / "code" / "py" / ".venv" / "lib"
    venv.mkdir(parents=True)
    (venv / "site.py").write_text("print(1)\n")

    pyc = home / "code" / "py" / "__pycache__"
    pyc.mkdir()
    (pyc / "mod.cpython-311.pyc").write_bytes(b"\x00" * 200)

    rust_debug = home / "code" / "rust" / "target" / "debug"
    rust_debug.mkdir(parents=True)
    (rust_debug / "app.d").write_bytes(b"\x00" * 400)

    return home


@pytest.fixture(autouse=True)
def _forbid_real_home_scan(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail tests if production scan() is pointed at the real home directory."""
    real_home = Path.home().resolve()

    from reclaim import scan as scan_mod

    original = scan_mod.scan

    def guarded(root, options=None, quarantine=None):
        resolved = Path(root).expanduser().resolve()
        if resolved == real_home:
            raise AssertionError(
                "tests must never scan the real user home; use the fake_home fixture"
            )
        return original(root, options=options, quarantine=quarantine)

    monkeypatch.setattr(scan_mod, "scan", guarded)
