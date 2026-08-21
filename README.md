# reclaim

Conservatively find bulky, stale junk (`node_modules`, Python virtualenvs, old Downloads installers) and **move it to a quarantine folder**. Default is **dry-run**. Nothing is deleted. Restore is a first-class command.

安全地找出体积大、长期不用的垃圾目录（`node_modules`、Python 虚拟环境、Downloads 里过期的安装包），**移动到隔离区**而不是删除。默认 **dry-run**。支持按清单恢复。

## Why / 为什么

Disk cleanup tools are easy to make dangerous. **Safety is the product**: reclaim never `rm -rf`s your files, never touches system paths, and never flags `.ssh`, `.gnupg`, Photos libraries, or `.git`.

清理工具很容易误删。**安全就是产品本身**：reclaim 不会 `rm -rf`，不会碰系统目录，也不会把 `.ssh`、`.gnupg`、照片库或 `.git` 当成垃圾。

## Install / 安装

```bash
python3 -m pip install -e ".[dev]"
```

Requires Python 3.11+. No runtime dependencies beyond the standard library.

需要 Python 3.11+。运行时只有标准库。

## Usage / 用法

```bash
# Dry-run (default): report only, move nothing
reclaim scan ~

# Scan Downloads and quarantine matches
reclaim scan ~/Downloads --apply --quarantine ~/.reclaim-quarantine

# Put files back from the manifest
reclaim restore ~/.reclaim-quarantine
```

```text
KIND            SIZE     LAST USED   PATH
node_modules    1.2 GB   40d ago     /Users/you/code/app/node_modules
old-installer   210 MB   180d ago    /Users/you/Downloads/OldIDE.dmg

2 item(s), 1.41 GB reclaimable
Dry-run (default). Nothing was moved.
```

Results are sorted by **size × staleness** (last opened or modified). Sizes are human-readable.

结果按 **体积 × 陈旧程度**（最近打开/修改时间）排序，并显示人类可读大小。

### Flags / 参数

| Flag | Default | Meaning |
| --- | --- | --- |
| `--apply` | off | Move matches. Requires `--quarantine`. |
| `--quarantine PATH` | none | Destination for moved items + `manifest.json`. |
| `--older-than DAYS` | `90` | Only flag `*.dmg` / `*.pkg` / `*.exe` / `*.zip` in Downloads this old. |
| `--include-target` | off | Also flag Rust `target/debug`. |
| `--pip-cache` | off | Opt in: `/.cache/pip` under the scan root. |
| `--huggingface-cache` | off | Opt in: `/.cache/huggingface`. |
| `--homebrew-cache` | off | Opt in: `Library/Caches/Homebrew` (never wholesale `~/Library`). |
| `--json` | off | Machine-readable output. |

## What it looks for / 扫描范围

**Default (conservative)**

- Directories named `node_modules`, `.venv`, `venv`, `__pycache__`
- Duplicate installers in `Downloads` (same file hash; keeps the newest)
- `*.dmg`, `*.pkg`, `*.exe`, `*.zip` in `Downloads` older than 90 days

**Opt-in only**

- pip / Hugging Face caches
- Homebrew caches
- Rust `target/debug`

**Never flagged / never walked as junk**

- `.ssh`, `.gnupg`, `.git`
- macOS Photos libraries (`*.photoslibrary`)
- macOS user `Library` as a whole
- The quarantine directory itself
- `/`, `/System`, `/usr`, `/bin` (operation refused)

## Restore / 恢复

`--apply` writes `manifest.json` inside the quarantine directory. `reclaim restore` reads that manifest and moves each item back to `original_path`. Existing destinations are skipped, not overwritten.

`--apply` 会在隔离区写入 `manifest.json`。`reclaim restore` 按清单移回原路径。若原路径已存在则跳过，绝不覆盖。

## Tests / 测试

Tests use an isolated fake home under `tmp_path`. They never scan your real `$HOME`.

测试只用临时目录里的假 home，**不会扫描真实用户目录**。

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest
```

## License

[MIT](LICENSE)
