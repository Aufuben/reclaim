from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from reclaim.models import Candidate, Manifest, ManifestItem
from reclaim.safety import (
    assert_quarantine_allowed,
    is_safe_to_move,
    looks_like_quarantine,
    resolve_path,
    ProtectedPathError,
)


MANIFEST_NAME = "manifest.json"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _manifest_path(quarantine: Path) -> Path:
    return quarantine / MANIFEST_NAME


def load_manifest(quarantine: Path) -> Manifest:
    path = _manifest_path(quarantine)
    if not path.is_file():
        stamp = _now()
        return Manifest(version=1, created_at=stamp, updated_at=stamp, items=[])
    raw = json.loads(path.read_text(encoding="utf-8"))
    items = [ManifestItem(**item) for item in raw.get("items", [])]
    return Manifest(
        version=int(raw.get("version", 1)),
        created_at=str(raw.get("created_at") or _now()),
        updated_at=str(raw.get("updated_at") or _now()),
        items=items,
    )


def save_manifest(quarantine: Path, manifest: Manifest) -> None:
    quarantine.mkdir(parents=True, exist_ok=True)
    path = _manifest_path(quarantine)
    tmp = path.with_name(path.name + ".tmp")
    payload = {
        "version": manifest.version,
        "created_at": manifest.created_at,
        "updated_at": manifest.updated_at,
        "items": [asdict(item) for item in manifest.items],
    }
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def apply_candidates(candidates: list[Candidate], quarantine: Path | str) -> tuple[Manifest, int]:
    dest_root = assert_quarantine_allowed(Path(quarantine))
    dest_root.mkdir(parents=True, exist_ok=True)
    (dest_root / "items").mkdir(exist_ok=True)

    manifest = load_manifest(dest_root)
    stamp = _now()
    if not manifest.created_at:
        manifest.created_at = stamp
    manifest.updated_at = stamp
    moved = 0

    for candidate in candidates:
        source = resolve_path(candidate.path)
        if not source.exists():
            continue
        if not is_safe_to_move(source, dest_root):
            continue
        item_id = str(uuid.uuid4())
        item_dir = dest_root / "items" / item_id
        item_dir.mkdir(parents=True, exist_ok=True)
        dest = item_dir / source.name
        shutil.move(str(source), str(dest))
        manifest.items.append(
            ManifestItem(
                id=item_id,
                kind=candidate.kind,
                original_path=str(source),
                quarantine_path=str(dest),
                size_bytes=candidate.size_bytes,
                moved_at=stamp,
                status="quarantined",
                reason=candidate.reason,
            )
        )
        moved += 1

    save_manifest(dest_root, manifest)
    return manifest, moved


def restore_quarantine(quarantine: Path | str) -> tuple[int, int]:
    dest_root = assert_quarantine_allowed(Path(quarantine))
    if not dest_root.exists():
        raise FileNotFoundError(f"quarantine does not exist: {dest_root}")
    if not looks_like_quarantine(dest_root) and not _manifest_path(dest_root).is_file():
        raise ProtectedPathError(
            f"no reclaim manifest found in {dest_root}; nothing to restore"
        )

    manifest = load_manifest(dest_root)
    restored = 0
    skipped = 0
    remaining: list[ManifestItem] = []

    for item in manifest.items:
        if item.status != "quarantined":
            remaining.append(item)
            continue
        source = Path(item.quarantine_path)
        original = Path(item.original_path)
        if not source.exists():
            skipped += 1
            remaining.append(item)
            continue
        if original.exists():
            skipped += 1
            remaining.append(item)
            continue
        original.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(original))
        item.status = "restored"
        restored += 1

    manifest.items = remaining
    manifest.updated_at = _now()
    save_manifest(dest_root, manifest)
    return restored, skipped
