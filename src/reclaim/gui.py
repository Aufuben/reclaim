from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from reclaim.models import Candidate, ScanOptions
from reclaim.quarantine import apply_candidates, load_manifest, restore_quarantine
from reclaim.safety import SafetyError, resolve_path
from reclaim.scan import scan
from reclaim.sizes import human_age, human_size

SCAN_LABEL = "扫描路径（输入）"
QUARANTINE_LABEL = "隔离目录（输出）"


@dataclass
class GuiActionResult:
    ok: bool
    dry_run: bool = True
    message: str = ""
    items: list[Candidate] = field(default_factory=list)
    moved: int = 0
    restored: int = 0
    skipped: int = 0
    scan_path: str = ""
    quarantine_path: str = ""


def absolute_display_path(raw: str) -> str:
    text = raw.strip()
    if not text:
        return ""
    return str(resolve_path(text))


def default_scan_path() -> str:
    return str(resolve_path(Path.home()))


def default_quarantine_path() -> str:
    return str(resolve_path(Path.home() / ".reclaim-quarantine"))


def _format_table(items: list[Candidate], now: float | None = None) -> str:
    now = time.time() if now is None else now
    if not items:
        return "Nothing to reclaim."

    kind_w = max(len("KIND"), max(len(item.kind) for item in items))
    size_w = max(len("SIZE"), max(len(item.human_size) for item in items))
    age_w = 10
    lines = [f"{'KIND'.ljust(kind_w)}  {'SIZE'.rjust(size_w)}  {'LAST USED'.ljust(age_w)}  PATH"]
    for item in items:
        age = human_age(now - item.last_used)
        lines.append(
            f"{item.kind.ljust(kind_w)}  {item.human_size.rjust(size_w)}  "
            f"{age.ljust(age_w)}  {item.path}"
        )
    total = sum(item.size_bytes for item in items)
    lines.append("")
    lines.append(f"{len(items)} item(s), {human_size(total)} reclaimable")
    return "\n".join(lines)


def _path_lines(scan_path: str = "", quarantine_path: str = "") -> str:
    lines = []
    if scan_path:
        lines.append(f"{SCAN_LABEL}: {scan_path}")
    if quarantine_path:
        lines.append(f"{QUARANTINE_LABEL}: {quarantine_path}")
    return "\n".join(lines)


def run_gui_scan(
    scan_path: str,
    quarantine: str = "",
    *,
    apply: bool = False,
    older_than: int = 90,
    include_target: bool = False,
    pip_cache: bool = False,
    huggingface_cache: bool = False,
    homebrew_cache: bool = False,
) -> GuiActionResult:
    scan_abs = absolute_display_path(scan_path)
    quarantine_abs = absolute_display_path(quarantine)
    if not scan_abs:
        return GuiActionResult(ok=False, dry_run=not apply, message="error: scan path is required")
    if apply and not quarantine_abs:
        return GuiActionResult(
            ok=False,
            dry_run=False,
            scan_path=scan_abs,
            message="error: apply requires a quarantine directory",
        )
    if older_than < 0:
        return GuiActionResult(
            ok=False,
            dry_run=not apply,
            scan_path=scan_abs,
            quarantine_path=quarantine_abs,
            message="error: --older-than must be >= 0",
        )

    options = ScanOptions(
        older_than_days=older_than,
        include_target=include_target,
        pip_cache=pip_cache,
        huggingface_cache=huggingface_cache,
        homebrew_cache=homebrew_cache,
    )
    try:
        items = scan(scan_abs, options=options, quarantine=quarantine_abs or None)
    except (SafetyError, FileNotFoundError, OSError) as exc:
        return GuiActionResult(
            ok=False,
            dry_run=not apply,
            scan_path=scan_abs,
            quarantine_path=quarantine_abs,
            message=f"error: {exc}",
        )

    table = _format_table(items)
    footer = _path_lines(scan_abs, quarantine_abs)
    if not apply:
        message = f"{table}\n\nDry-run (default). Nothing was moved."
        if footer:
            message = f"{message}\n{footer}"
        return GuiActionResult(
            ok=True,
            dry_run=True,
            message=message,
            items=items,
            scan_path=scan_abs,
            quarantine_path=quarantine_abs,
        )

    try:
        _manifest, moved = apply_candidates(items, quarantine_abs)
    except (SafetyError, FileNotFoundError, OSError) as exc:
        return GuiActionResult(
            ok=False,
            dry_run=False,
            items=items,
            scan_path=scan_abs,
            quarantine_path=quarantine_abs,
            message=f"{table}\n\nerror: {exc}",
        )

    message = (
        f"{table}\n\nMoved {moved} item(s) to {quarantine_abs} "
        "(restore with: reclaim restore DIR)"
    )
    if footer:
        message = f"{message}\n{footer}"
    return GuiActionResult(
        ok=True,
        dry_run=False,
        message=message,
        items=items,
        moved=moved,
        scan_path=scan_abs,
        quarantine_path=quarantine_abs,
    )


def run_gui_restore(quarantine: str) -> GuiActionResult:
    quarantine_abs = absolute_display_path(quarantine)
    if not quarantine_abs:
        return GuiActionResult(
            ok=False,
            dry_run=False,
            message="error: restore requires a quarantine directory",
        )
    try:
        restored, skipped = restore_quarantine(quarantine_abs)
        remaining = [
            item
            for item in load_manifest(Path(quarantine_abs)).items
            if item.status == "quarantined"
        ]
    except (SafetyError, FileNotFoundError, OSError) as exc:
        return GuiActionResult(
            ok=False,
            dry_run=False,
            quarantine_path=quarantine_abs,
            message=f"error: {exc}",
        )

    lines = [f"Restored {restored} item(s) from {quarantine_abs}"]
    if skipped:
        lines.append(f"Skipped {skipped} item(s) (missing source or original path already exists)")
    if remaining:
        lines.append(f"{len(remaining)} item(s) remain in quarantine")
    lines.append(f"{QUARANTINE_LABEL}: {quarantine_abs}")
    return GuiActionResult(
        ok=True,
        dry_run=False,
        message="\n".join(lines),
        restored=restored,
        skipped=skipped,
        quarantine_path=quarantine_abs,
    )


class ReclaimApp:
    def __init__(self, root) -> None:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk

        self._root = root
        self._tk = tk
        self._filedialog = filedialog
        self._messagebox = messagebox

        root.title("reclaim")
        root.minsize(720, 480)

        self.scan_var = tk.StringVar(value=default_scan_path())
        self.quarantine_var = tk.StringVar(value=default_quarantine_path())
        self.scan_abs_var = tk.StringVar()
        self.quarantine_abs_var = tk.StringVar()
        self.older_than_var = tk.StringVar(value="90")
        self.include_target_var = tk.BooleanVar(value=False)
        self.pip_cache_var = tk.BooleanVar(value=False)
        self.huggingface_cache_var = tk.BooleanVar(value=False)
        self.homebrew_cache_var = tk.BooleanVar(value=False)

        pad = {"padx": 10, "pady": 4}
        main = ttk.Frame(root, padding=8)
        main.pack(fill=tk.BOTH, expand=True)

        self._scan_label = ttk.Label(main, text=SCAN_LABEL)
        self._scan_label.pack(anchor=tk.W, **pad)
        scan_row = ttk.Frame(main)
        scan_row.pack(fill=tk.X, **pad)
        ttk.Entry(scan_row, textvariable=self.scan_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(scan_row, text="浏览…", command=self._browse_scan).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Label(main, textvariable=self.scan_abs_var, foreground="#333").pack(anchor=tk.W, padx=10)

        self._quarantine_label = ttk.Label(main, text=QUARANTINE_LABEL)
        self._quarantine_label.pack(anchor=tk.W, **pad)
        q_row = ttk.Frame(main)
        q_row.pack(fill=tk.X, **pad)
        ttk.Entry(q_row, textvariable=self.quarantine_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(q_row, text="浏览…", command=self._browse_quarantine).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Label(main, textvariable=self.quarantine_abs_var, foreground="#333").pack(anchor=tk.W, padx=10)

        opts = ttk.Frame(main)
        opts.pack(fill=tk.X, **pad)
        ttk.Label(opts, text="保留天数").pack(side=tk.LEFT)
        ttk.Spinbox(opts, from_=0, to=3650, width=6, textvariable=self.older_than_var).pack(
            side=tk.LEFT, padx=(6, 16)
        )
        ttk.Checkbutton(opts, text="Rust target/debug", variable=self.include_target_var).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Checkbutton(opts, text="pip cache", variable=self.pip_cache_var).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Checkbutton(opts, text="huggingface cache", variable=self.huggingface_cache_var).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Checkbutton(opts, text="homebrew cache", variable=self.homebrew_cache_var).pack(side=tk.LEFT)

        actions = ttk.Frame(main)
        actions.pack(fill=tk.X, pady=8, padx=10)
        ttk.Button(actions, text="预览扫描", command=self._on_preview).pack(side=tk.LEFT)
        ttk.Button(actions, text="移入隔离区", command=self._on_apply).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(actions, text="从隔离区还原", command=self._on_restore).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Label(actions, text="默认只预览，移入隔离区需单独确认").pack(side=tk.LEFT, padx=(16, 0))

        ttk.Label(main, text="结果").pack(anchor=tk.W, padx=10)
        self._result = tk.Text(main, height=16, wrap=tk.WORD)
        self._result.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 8))

        self.scan_var.trace_add("write", lambda *_: self._refresh_abs())
        self.quarantine_var.trace_add("write", lambda *_: self._refresh_abs())
        self._refresh_abs()

    def scan_label_text(self) -> str:
        return str(self._scan_label.cget("text"))

    def quarantine_label_text(self) -> str:
        return str(self._quarantine_label.cget("text"))

    def displayed_scan_path(self) -> str:
        return self.scan_abs_var.get()

    def displayed_quarantine_path(self) -> str:
        return self.quarantine_abs_var.get()

    def apply_requested(self) -> bool:
        return False

    def _refresh_abs(self) -> None:
        scan_abs = absolute_display_path(self.scan_var.get())
        q_abs = absolute_display_path(self.quarantine_var.get())
        self.scan_abs_var.set(scan_abs)
        self.quarantine_abs_var.set(q_abs)

    def _browse_scan(self) -> None:
        self._pick_directory(self.scan_var, SCAN_LABEL)

    def _browse_quarantine(self) -> None:
        self._pick_directory(self.quarantine_var, QUARANTINE_LABEL)

    def _pick_directory(self, var, title: str) -> None:
        current = absolute_display_path(var.get())
        initial = current if current and Path(current).exists() else default_scan_path()
        chosen = self._filedialog.askdirectory(title=title, initialdir=initial)
        if chosen:
            var.set(chosen)

    def _older_than(self) -> int:
        try:
            return int(self.older_than_var.get().strip())
        except ValueError:
            return -1

    def _scan_kwargs(self) -> dict:
        return {
            "scan_path": self.displayed_scan_path() or self.scan_var.get(),
            "quarantine": self.displayed_quarantine_path() or self.quarantine_var.get(),
            "older_than": self._older_than(),
            "include_target": bool(self.include_target_var.get()),
            "pip_cache": bool(self.pip_cache_var.get()),
            "huggingface_cache": bool(self.huggingface_cache_var.get()),
            "homebrew_cache": bool(self.homebrew_cache_var.get()),
        }

    def _set_result(self, text: str) -> None:
        self._result.delete("1.0", self._tk.END)
        self._result.insert("1.0", text)

    def _on_preview(self) -> None:
        result = run_gui_scan(**self._scan_kwargs(), apply=False)
        self._set_result(result.message)

    def _on_apply(self) -> None:
        kwargs = self._scan_kwargs()
        quarantine = kwargs["quarantine"]
        scan_path = kwargs["scan_path"]
        if not quarantine:
            self._set_result("error: apply requires a quarantine directory")
            return
        confirmed = self._messagebox.askokcancel(
            "移入隔离区",
            f"将把匹配项移入隔离目录：\n{quarantine}\n\n扫描路径：\n{scan_path}",
        )
        if not confirmed:
            return
        result = run_gui_scan(**kwargs, apply=True)
        self._set_result(result.message)

    def _on_restore(self) -> None:
        quarantine = self.displayed_quarantine_path() or self.quarantine_var.get()
        if not quarantine:
            self._set_result("error: restore requires a quarantine directory")
            return
        confirmed = self._messagebox.askokcancel(
            "从隔离区还原",
            f"将从以下隔离目录还原：\n{absolute_display_path(quarantine) or quarantine}",
        )
        if not confirmed:
            return
        result = run_gui_restore(quarantine)
        self._set_result(result.message)


def launch() -> int:
    try:
        import tkinter as tk
    except ImportError:
        print("error: tkinter is required for reclaim gui", file=sys.stderr)
        return 1

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(f"error: cannot open window: {exc}", file=sys.stderr)
        return 1

    ReclaimApp(root)
    root.mainloop()
    return 0
