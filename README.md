# reclaim

扫描体积大、较久未用的目录（`node_modules`、Python 虚拟环境、Downloads 里的旧安装包等），可选移到隔离区。

## 安装

Python 3.11+。无第三方运行时依赖。

```bash
pip install .
```

或：

```bash
pip install git+https://github.com/Aufuben/reclaim.git
```

## 用法

默认 dry-run，只打印结果。`--apply` 必须同时给 `--quarantine`。

```bash
reclaim scan ~
reclaim scan ~/Downloads --apply --quarantine ~/.reclaim-quarantine
reclaim restore ~/.reclaim-quarantine
```

`--apply` 在隔离区写入 `manifest.json`。`restore` 按清单移回原路径；原路径已存在则跳过。

默认会标出名为 `node_modules`、`.venv`、`venv`、`__pycache__` 的目录，以及 Downloads 里哈希重复或超过 `--older-than` 天（默认 90）的 `*.dmg` / `*.pkg` / `*.exe` / `*.zip`。

## 选项

| 参数 | 默认 | 含义 |
| --- | --- | --- |
| `--apply` | 关 | 移动匹配项（必须配 `--quarantine`） |
| `--quarantine PATH` | 无 | 隔离目录 |
| `--older-than DAYS` | `90` | Downloads 安装包/压缩包的年龄阈值 |
| `--include-target` | 关 | 同时标出 Rust `target/debug` |
| `--pip-cache` | 关 | 扫描根下的 `.cache/pip` |
| `--huggingface-cache` | 关 | 扫描根下的 `.cache/huggingface` |
| `--homebrew-cache` | 关 | 扫描根下的 `Library/Caches/Homebrew` |
| `--json` | 关 | JSON 输出 |

不扫描 `/`、`/System`、`/usr`、`/bin`，以及 `.ssh`、`.gnupg`、`.git`、Photos 资料库。

## 图形界面

可选本地窗口（需本机 Python 带 tkinter）。扫描路径（输入）和隔离目录（输出）始终显示绝对路径。默认只预览；移入隔离区需单独确认。还原使用隔离目录。

```bash
reclaim gui
```

## English

Find bulky, stale junk and optionally move it to a quarantine folder. Default is dry-run. Restore with `reclaim restore DIR`.

## 许可

MIT
