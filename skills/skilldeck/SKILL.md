---
name: skilldeck
description: >-
  Opens the SkillDeck visual skills.sh browser and local Agent Skills manager panel
  in Antigravity. Use when the user asks to visually browse skills.sh, open SkillDeck
  or the skills panel/dashboard, or inspect installed skills in a GUI. Don't use for
  headless CLI skill installation when the user only wants a silent terminal install.
---

# SkillDeck Visual Manager

When the user asks to open the visual `skills.sh` browser, view the skills leaderboard UI, or manage their installed Agent Skills in a panel:

1. Call the `open_skilldeck` MCP tool:
   - Pass `query` if the user mentioned a topic (e.g. `{"query": "frontend"}` or `{"query": "react"}`).
   - Pass `tab: "installed"` if the user asked to inspect or clean up their locally installed skills.
   - Pass `workspacePath` set to the active workspace root directory if one is open, so workspace-scoped skills (`.agents/skills/`) appear alongside global skills.
2. Tell the user the SkillDeck panel is open (they can also open it anytime from the left sidebar **SkillDeck** entry or the side pane **`+`** menu).
