# Antigravity SkillDeck

> **Native Visual `skills.sh` Browser & Local Agent Skills Manager for Google Antigravity**  
> Zero Login · Zero API Keys · Zero Third-Party Python Dependencies · `.skill-lock.json` Compatible

[中文文档](./README.md)

**Antigravity SkillDeck** is a native **MCP App** plugin (implementing SEP-1865) for **Google Antigravity**. It embeds the open [skills.sh](https://www.skills.sh) ecosystem directly inside Antigravity's left sidebar, auxiliary side pane (`+` menu), and inline chat canvas.

## Highlights

- **Credential-Free `skills.sh` Discovery**: Browse top leaderboard skills and run fuzzy searches live against `www.skills.sh` with zero login or API tokens.
- **Full `SKILL.md` Inspector**: Preview rendered guides or raw Markdown before installing, and copy `npx skills add` commands in one click.
- **Antigravity Context Budget Meter**: Audits every `SKILL.md` against Antigravity's **24 KB preload ceiling** and **45 KiB / 800-line single-read ceiling** with token estimates.
- **Multi-Scope One-Click Install & Remove**:
  - `Global (~/.agents/skills)` — maintains `~/.agents/.skill-lock.json` for full interoperability with `npx skills`, Claude Code, Cursor, and Codex;
  - `Antigravity Global (~/.gemini/config/skills)` — Antigravity-specific global scope;
  - `Workspace (<project>/.agents/skills)` — project-scoped skills ready to commit to Git.
- **Pure Python 3.8+ Standard Library Backend**: No `pip install` or Node.js runtime required. Uses `git sparse-checkout` to preserve companion `references/`, `scripts/`, and `LICENSE` files (with automatic raw HTTPS fallback).
- **Live Host Theme Sync & Bilingual UI**: Seamless light/dark theme synchronization with one-click `中文 / EN` toggle.

## Installation

```bash
git clone https://github.com/gyl-coding/antigravity-skilldeck.git
cd antigravity-skilldeck
python3 install.py   # or `python install.py` on Windows
```

Or via Antigravity CLI:

```bash
agy plugin install https://github.com/gyl-coding/antigravity-skilldeck
```

## Development & Rebuilding UI

No Node.js toolchain is required to rebuild the single-file `dist/app.html` bundle:

```bash
python3 scripts/build_ui.py
python3 -m unittest discover -s tests -v
```

## License

[MIT](./LICENSE)
