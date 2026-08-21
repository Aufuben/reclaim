"""Hard safety rails. Safety is the product."""

from __future__ import annotations

from pathlib import Path

DANGEROUS_EXACT = {Path("/")}
DANGEROUS_PREFIXES = (Path("/System"), Path("/usr"), Path("/bin"))

PROTECTED_DIR_NAMES = frozenset({".ssh", ".gnupg"})
SKIP_WALK_NAMES = frozenset(
    {
        ".ssh",
        ".gnupg",
        ".git",
        ".Trash",
        ".cache",
        ".reclaim-quarantine",
    }
)


class SafetyError(Exception):
    """Base class for refused operations."""


class DangerousPathError(SafetyError):
    """Refused because the path is a system location."""


class ProtectedPathError(SafetyError):
    """Refused because the path is a user-protected location."""


def resolve_path(path: Path | str) -> Path:
    candidate = Path(path).expanduser()
    try:
        return candidate.resolve()
    except OSError:
        return candidate.absolute()


def is_dangerous_path(path: Path | str) -> bool:
    resolved = resolve_path(path)
    if resolved in DANGEROUS_EXACT:
        return True
    for prefix in DANGEROUS_PREFIXES:
        if resolved == prefix or prefix in resolved.parents:
            return True
    return False


def _parts(path: Path) -> tuple[str, ...]:
    return resolve_path(path).parts


def is_protected_user_path(path: Path | str) -> bool:
    parts = _parts(path)
    if any(part in PROTECTED_DIR_NAMES for part in parts):
        return True
    if any(part.endswith(".photoslibrary") for part in parts):
        return True
    return False


def looks_like_macos_user_library(path: Path) -> bool:
    if path.name != "Library":
        return False
    markers = {"Application Support", "Caches", "Preferences", "Containers"}
    try:
        children = {child.name for child in path.iterdir()}
    except OSError:
        return False
    return bool(children & markers)


def looks_like_quarantine(path: Path) -> bool:
    try:
        return (path / "manifest.json").is_file() and (path / "items").is_dir()
    except OSError:
        return False


def is_inside(path: Path, parent: Path) -> bool:
    try:
        resolve_path(path).relative_to(resolve_path(parent))
        return True
    except ValueError:
        return False


def would_affect_quarantine(src: Path, quarantine: Path) -> bool:
    source = resolve_path(src)
    target = resolve_path(quarantine)
    if source == target:
        return True
    if is_inside(source, target) or is_inside(target, source):
        return True
    return False


def should_skip_walking(path: Path, scan_root: Path, quarantine: Path | None = None) -> bool:
    resolved = resolve_path(path)
    root = resolve_path(scan_root)
    if resolved == root:
        return False
    if path.name in SKIP_WALK_NAMES or path.name in PROTECTED_DIR_NAMES:
        return True
    if path.name.endswith(".photoslibrary"):
        return True
    if looks_like_macos_user_library(path):
        return True
    if looks_like_quarantine(path):
        return True
    if quarantine is not None and resolve_path(quarantine) == resolved:
        return True
    if is_dangerous_path(path) or is_protected_user_path(path):
        return True
    return False


def scan_root_refusal(path: Path) -> str | None:
    if is_dangerous_path(path):
        return (
            f"refusing to operate on dangerous path: {resolve_path(path)}\n"
            "reclaim never scans or modifies /, /System, /usr, or /bin"
        )
    if is_protected_user_path(path):
        return (
            f"refusing to operate on protected path: {resolve_path(path)}\n"
            "reclaim never touches .ssh, .gnupg, or Photos libraries"
        )
    resolved = resolve_path(path)
    if resolved.name == ".git" or looks_like_quarantine(resolved):
        return f"refusing to operate on protected path: {resolved}"
    return None


def assert_scan_allowed(path: Path) -> Path:
    resolved = resolve_path(path)
    reason = scan_root_refusal(resolved)
    if reason:
        if is_dangerous_path(resolved):
            raise DangerousPathError(reason)
        raise ProtectedPathError(reason)
    return resolved


def assert_quarantine_allowed(path: Path) -> Path:
    resolved = resolve_path(path)
    if is_dangerous_path(resolved):
        raise DangerousPathError(
            f"refusing to use dangerous quarantine path: {resolved}\n"
            "reclaim never writes to /, /System, /usr, or /bin"
        )
    if is_protected_user_path(resolved):
        raise ProtectedPathError(
            f"refusing to use protected quarantine path: {resolved}"
        )
    return resolved


def is_safe_to_move(path: Path, quarantine: Path) -> bool:
    if is_dangerous_path(path) or is_protected_user_path(path):
        return False
    if resolve_path(path).name == ".git":
        return False
    if would_affect_quarantine(path, quarantine):
        return False
    if looks_like_macos_user_library(path):
        return False
    return True
