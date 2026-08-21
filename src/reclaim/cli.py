from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from reclaim import __version__
from reclaim.models import Candidate, ScanOptions
from reclaim.quarantine import apply_candidates, load_manifest, restore_quarantine
from reclaim.safety import SafetyError
from reclaim.scan import scan
from reclaim.sizes import human_age, human_size


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reclaim",
        description=(
            "Find bulky, stale junk and optionally move it to a quarantine folder. "
            "Default is dry-run. Nothing is deleted."
        ),
    )
    parser.add_argument("--version", action="version", version=f"reclaim {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    scan_parser = sub.add_parser(
        "scan",
        help="Scan a tree for reclaimable junk (dry-run by default)",
    )
    scan_parser.add_argument("path", type=Path, help="Directory to scan (e.g. ~ or ~/Downloads)")
    scan_parser.add_argument(
        "--apply",
        action="store_true",
        help="Move matches into --quarantine (required together)",
    )
    scan_parser.add_argument(
        "--quarantine",
        type=Path,
        help="Quarantine directory (required with --apply)",
    )
    scan_parser.add_argument(
        "--older-than",
        type=int,
        default=90,
        metavar="DAYS",
        help="Age threshold for Downloads installers/archives (default: 90)",
    )
    scan_parser.add_argument(
        "--include-target",
        action="store_true",
        help="Also flag Rust target/debug directories",
    )
    scan_parser.add_argument(
        "--pip-cache",
        action="store_true",
        help="Opt in: include ~/.cache/pip under the scan root",
    )
    scan_parser.add_argument(
        "--huggingface-cache",
        action="store_true",
        help="Opt in: include ~/.cache/huggingface under the scan root",
    )
    scan_parser.add_argument(
        "--homebrew-cache",
        action="store_true",
        help="Opt in: include Library/Caches/Homebrew under the scan root",
    )
    scan_parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON instead of a table",
    )

    restore_parser = sub.add_parser(
        "restore",
        help="Move quarantined items back to their original paths",
    )
    restore_parser.add_argument(
        "quarantine",
        type=Path,
        help="Quarantine directory that contains manifest.json",
    )

    sub.add_parser(
        "gui",
        help="Open a local window to scan, quarantine, and restore",
    )
    return parser


def _print_table(items: list[Candidate], now: float | None = None) -> None:
    import time

    now = time.time() if now is None else now
    if not items:
        print("Nothing to reclaim.")
        return

    kind_w = max(len("KIND"), max(len(item.kind) for item in items))
    size_w = max(len("SIZE"), max(len(item.human_size) for item in items))
    age_w = 10
    print(f"{'KIND'.ljust(kind_w)}  {'SIZE'.rjust(size_w)}  {'LAST USED'.ljust(age_w)}  PATH")
    for item in items:
        age = human_age(now - item.last_used)
        print(
            f"{item.kind.ljust(kind_w)}  {item.human_size.rjust(size_w)}  "
            f"{age.ljust(age_w)}  {item.path}"
        )
    total = sum(item.size_bytes for item in items)
    print()
    print(f"{len(items)} item(s), {human_size(total)} reclaimable")


def _items_payload(items: list[Candidate]) -> list[dict[str, object]]:
    import time

    now = time.time()
    return [
        {
            "path": str(item.path),
            "kind": item.kind,
            "size_bytes": item.size_bytes,
            "human_size": item.human_size,
            "last_used": item.last_used,
            "last_used_human": human_age(now - item.last_used),
            "score": item.score,
            "reason": item.reason,
        }
        for item in items
    ]


def _cmd_scan(args: argparse.Namespace) -> int:
    if args.apply and args.quarantine is None:
        print("error: --apply requires --quarantine PATH", file=sys.stderr)
        return 2
    if args.older_than < 0:
        print("error: --older-than must be >= 0", file=sys.stderr)
        return 2

    options = ScanOptions(
        older_than_days=args.older_than,
        include_target=args.include_target,
        pip_cache=args.pip_cache,
        huggingface_cache=args.huggingface_cache,
        homebrew_cache=args.homebrew_cache,
    )
    items = scan(args.path, options=options, quarantine=args.quarantine)

    if args.json:
        payload = {
            "dry_run": not args.apply,
            "root": str(Path(args.path).expanduser()),
            "total_bytes": sum(item.size_bytes for item in items),
            "items": _items_payload(items),
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        _print_table(items)

    if not args.apply:
        if not args.json:
            print("Dry-run (default). Nothing was moved.")
            print("Re-run with: reclaim scan PATH --apply --quarantine DIR")
        return 0

    _manifest, moved_count = apply_candidates(items, args.quarantine)
    if not args.json:
        print()
        print(
            f"Moved {moved_count} item(s) to {Path(args.quarantine).expanduser()} "
            "(restore with: reclaim restore DIR)"
        )
    return 0


def _cmd_restore(args: argparse.Namespace) -> int:
    restored, skipped = restore_quarantine(args.quarantine)
    print(f"Restored {restored} item(s) from {Path(args.quarantine).expanduser()}")
    if skipped:
        print(f"Skipped {skipped} item(s) (missing source or original path already exists)")
    remaining = [
        item
        for item in load_manifest(Path(args.quarantine)).items
        if item.status == "quarantined"
    ]
    if remaining:
        print(f"{len(remaining)} item(s) remain in quarantine")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        return int(code)

    try:
        if args.command == "scan":
            rc = _cmd_scan(args)
        elif args.command == "restore":
            rc = _cmd_restore(args)
        elif args.command == "gui":
            from reclaim.gui import launch

            rc = launch()
        else:
            parser.print_help()
            rc = 2
    except SafetyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if argv is None:
        raise SystemExit(rc)
    return rc
