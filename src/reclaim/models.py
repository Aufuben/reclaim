from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class ScanOptions:
    older_than_days: int = 90
    include_target: bool = False
    pip_cache: bool = False
    huggingface_cache: bool = False
    homebrew_cache: bool = False


@dataclass
class Candidate:
    path: Path
    kind: str
    size_bytes: int
    last_used: float
    score: float
    reason: str

    @property
    def human_size(self) -> str:
        from reclaim.sizes import human_size

        return human_size(self.size_bytes)


@dataclass
class ManifestItem:
    id: str
    kind: str
    original_path: str
    quarantine_path: str
    size_bytes: int
    moved_at: str
    status: str = "quarantined"
    reason: str = ""


@dataclass
class Manifest:
    version: int = 1
    created_at: str = ""
    updated_at: str = ""
    items: list[ManifestItem] = field(default_factory=list)
