from __future__ import annotations

import json
from pathlib import Path

from reclaim.cli import main


def test_apply_requires_quarantine(fake_home: Path) -> None:
    nm = fake_home / "code" / "app" / "node_modules"
    rc = main(["scan", str(fake_home), "--apply"])
    assert rc != 0
    assert nm.is_dir()


def test_apply_moves_to_quarantine_and_restore_puts_back(
    fake_home: Path, tmp_path: Path
) -> None:
    quarantine = tmp_path / "quarantine"
    nm = fake_home / "code" / "app" / "node_modules"
    dmg = fake_home / "Downloads" / "OldInstaller.dmg"
    ssh_key = fake_home / ".ssh" / "id_rsa"
    js = nm / "left-pad" / "index.js"
    original_js = js.read_text()

    rc = main(
        [
            "scan",
            str(fake_home),
            "--apply",
            "--quarantine",
            str(quarantine),
        ]
    )
    assert rc == 0
    assert not nm.exists()
    assert not dmg.exists()
    assert ssh_key.is_file()

    manifest_path = quarantine / "manifest.json"
    assert manifest_path.is_file()
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert payload["items"]
    originals = {item["original_path"] for item in payload["items"]}
    assert str(nm.resolve()) in originals
    assert str(dmg.resolve()) in originals
    assert all(".ssh" not in item["original_path"] for item in payload["items"])

    rc = main(["restore", str(quarantine)])
    assert rc == 0
    assert nm.is_dir()
    assert dmg.is_file()
    assert (nm / "left-pad" / "index.js").read_text() == original_js
    assert ssh_key.is_file()
