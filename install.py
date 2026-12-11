#!/usr/bin/env python3
"""
Cross-platform local installer for Antigravity SkillDeck.

Copies the plugin bundle into `~/.gemini/config/plugins/skilldeck/` and adapts
`mcp_config.json` to a verified Python 3.8+ executable if `python` is unavailable on POSIX.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
PLUGIN_DIR_NAME = "skilldeck"

INCLUDE_ITEMS = [
    "plugin.json",
    "mcp_config.json",
    "README.md",
    "LICENSE",
    "assets",
    "dist",
    "server",
    "skills",
]


def resolve_plugins_root() -> Path:
    home = Path.home()
    return home / ".gemini" / "config" / "plugins"


def resolve_python_command() -> str:
    # Prefer portable command name when resolvable on PATH; fall back to current interpreter path.
    if os.name == "nt":
        if shutil.which("python"):
            return "python"
    else:
        if shutil.which("python3"):
            return "python3"
        if shutil.which("python"):
            return "python"
    return sys.executable


def notify_language_server_refresh() -> bool:
    ls_addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not ls_addr or not csrf:
        return False
    url = f"http://{ls_addr}/exa.language_server_pb.LanguageServerService/RefreshMcpServers"
    body = b"{}"
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-codeium-csrf-token": csrf,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=4):
            return True
    except Exception:
        return False


def copy_tree_in_place(src_dir: Path, dst_dir: Path) -> None:
    dst_dir.mkdir(parents=True, exist_ok=True)
    for item in src_dir.iterdir():
        if item.name in ("__pycache__",) or item.suffix in (".pyc", ".pyo"):
            continue
        target = dst_dir / item.name
        if item.is_dir():
            copy_tree_in_place(item, target)
        else:
            shutil.copy2(str(item), str(target))


def install() -> int:
    if sys.version_info < (3, 8):
        sys.stderr.write("Error: Python 3.8 or newer is required.\n")
        return 1

    dist_html = REPO_ROOT / "dist" / "app.html"
    if not dist_html.exists():
        build_script = REPO_ROOT / "scripts" / "build_ui.py"
        if build_script.exists():
            import subprocess

            subprocess.run([sys.executable, str(build_script)], check=True)

    # Sync files in-place so Windows allows hot-updating while the MCP server holds cwd
    dest_dir = resolve_plugins_root() / PLUGIN_DIR_NAME
    dest_dir.mkdir(parents=True, exist_ok=True)

    for rel in INCLUDE_ITEMS:
        src = REPO_ROOT / rel
        if not src.exists():
            continue
        dst = dest_dir / rel
        if src.is_dir():
            copy_tree_in_place(src, dst)
        else:
            shutil.copy2(str(src), str(dst))

    # Ensure mcp_config.json points to a valid python command on the host OS
    mcp_cfg_path = dest_dir / "mcp_config.json"
    cfg = json.loads(mcp_cfg_path.read_text(encoding="utf-8"))
    cfg["mcpServers"]["server"]["command"] = resolve_python_command()
    mcp_cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    refreshed = notify_language_server_refresh()
    print(f"Installed SkillDeck plugin to: {dest_dir}")
    if refreshed:
        print("Triggered live Antigravity MCP server refresh (skilldeck_server).")
    else:
        print("Antigravity will auto-discover the plugin on the next turn or panel open.")
    return 0


if __name__ == "__main__":
    raise SystemExit(install())
