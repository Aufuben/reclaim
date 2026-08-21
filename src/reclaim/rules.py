from __future__ import annotations

from pathlib import Path

from reclaim.models import ScanOptions

INSTALLER_SUFFIXES = {".dmg", ".pkg", ".exe", ".zip"}

DIR_KINDS = {
    "node_modules": "node_modules",
    ".venv": "venv",
    "venv": "venv",
    "__pycache__": "pycache",
}

DIR_REASONS = {
    "node_modules": "regenerable dependency directory",
    "venv": "regenerable Python virtualenv",
    "pycache": "regenerable Python bytecode cache",
    "rust-target": "regenerable Rust debug build (opt-in)",
    "old-installer": "old installer or archive in Downloads",
    "duplicate-installer": "duplicate installer in Downloads",
    "pip-cache": "pip cache (opt-in)",
    "huggingface-cache": "Hugging Face cache (opt-in)",
    "homebrew-cache": "Homebrew cache (opt-in)",
}


def dir_kind(path: Path, options: ScanOptions) -> str | None:
    name = path.name
    if name in DIR_KINDS:
        return DIR_KINDS[name]
    if (
        options.include_target
        and name == "debug"
        and path.parent.name == "target"
        and path.is_dir()
    ):
        return "rust-target"
    return None


def is_installer_file(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in INSTALLER_SUFFIXES


def under_downloads(path: Path, scan_root: Path) -> bool:
    parts = path.parts
    if "Downloads" in parts:
        return True
    return scan_root.name == "Downloads"


def reason_for(kind: str) -> str:
    return DIR_REASONS.get(kind, kind)
