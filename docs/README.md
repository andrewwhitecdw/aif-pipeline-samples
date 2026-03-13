# AIF Pipeline Samples documentation (Sphinx source)

This folder is the **source** for the built HTML documentation. The content you edit lives here.

## What lives where

| Location | Purpose |
|----------|--------|
| **`docs/`** (this folder) | Sphinx project and **all documentation source**: `.md` files, `conf.py`, `_static/`, and so on. This is the single source of truth for the docs. |
| **`docs/get-started/`**, **`docs/about/`**, **`docs/workflows/`**, **`docs/reference/`** | The markdown (`.md`) files that become the built site. Edit these to change the documentation. |
| **`docs/_build/html/`** | Generated when you build. **Not in git** (refer to `.gitignore`). CI or a publish step should build and deploy from source. |

## Summary

- **On main, `docs/`** = Sphinx **source only** (no built HTML in the repo).
- **The .md files** = In `docs/` and its subfolders (`get-started/`, `about/`, `workflows/`, `reference/`). That is the right place for them.

## Build

From the repository root:

```bash
uv sync --group docs
uv run sphinx-build -b html docs docs/_build/html
# Output: docs/_build/html/index.html (do not commit _build/)
```
