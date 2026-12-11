#!/usr/bin/env python3
"""Remove the locally installed SkillDeck plugin from `~/.gemini/config/plugins/skilldeck`."""
from __future__ import annotations

import shutil
from pathlib import Path


def uninstall() -> int:
    target = Path.home() / ".gemini" / "config" / "plugins" / "skilldeck"
    if not target.exists():
        print(f"SkillDeck is not installed at {target}")
        return 0
    shutil.rmtree(str(target))
    print(f"Removed SkillDeck from {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(uninstall())
