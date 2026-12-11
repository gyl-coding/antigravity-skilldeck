#!/usr/bin/env python3
"""
SkillDeck MCP App Server for Google Antigravity.

Zero-dependency Python 3.8+ MCP Stdio server implementing SEP-1865 (MCP Apps)
with `aux_pane`, `global`, and inline UI support for browsing https://www.skills.sh
and managing local Agent Skills.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional

# Ensure parent repo root is importable regardless of working directory
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from server.skills_service import SEED_LEADERBOARD, SkillsManager  # noqa: E402

SERVER_NAME = "skilldeck"
SERVER_VERSION = "0.1.0"
APP_URI = "ui://skilldeck/app.html"

SUPPORTED_PROTOCOLS = {
    "2025-11-25",
    "2025-06-18",
    "2025-03-26",
    "2024-11-05",
}


def get_app_html_path() -> Path:
    env_override = os.environ.get("SKILLDECK_APP_HTML", "").strip()
    if env_override:
        return Path(env_override)
    return REPO_ROOT / "dist" / "app.html"


def build_tools_manifest() -> List[Dict[str, Any]]:
    app_only_meta = {"ui": {"visibility": ["app"]}}
    return [
        {
            "name": "open_skilldeck",
            "title": "SkillDeck",
            "description": (
                "Open the SkillDeck visual manager for skills.sh and local Agent Skills. "
                "Supports searching the skills.sh leaderboard, previewing SKILL.md files and "
                "Antigravity context budgets, and installing or uninstalling skills."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Optional search keyword for skills.sh (e.g. 'frontend', 'react', 'mcp').",
                    },
                    "tab": {
                        "type": "string",
                        "enum": ["discover", "installed"],
                        "description": "Initial view tab ('discover' or 'installed').",
                    },
                    "workspacePath": {
                        "type": "string",
                        "description": "Optional active workspace root path for project-scoped skills.",
                    },
                },
            },
            "_meta": {
                "ui": {
                    "resourceUri": APP_URI,
                    "visibility": ["model", "app"],
                },
                "com.google.antigravity/ui": {
                    "entrypoints": [
                        {"type": "aux_pane", "title": "SkillDeck"},
                        {"type": "global", "title": "SkillDeck"},
                    ]
                },
            },
        },
        {
            "name": "app_get_state",
            "title": "Get SkillDeck State",
            "description": "Load installed skills and leaderboard data for the SkillDeck UI.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "refreshLive": {"type": "boolean"},
                    "workspacePath": {"type": "string"},
                },
            },
            "_meta": app_only_meta,
        },
        {
            "name": "app_search_skills",
            "title": "Search skills.sh Registry",
            "description": "Query the public skills.sh registry without authentication.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "limit": {"type": "integer"},
                    "workspacePath": {"type": "string"},
                },
            },
            "_meta": app_only_meta,
        },
        {
            "name": "app_preview_skill",
            "title": "Preview SKILL.md",
            "description": "Fetch full SKILL.md content and Antigravity size budget metrics.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "skillId": {"type": "string"},
                    "source": {"type": "string"},
                    "scope": {"type": "string"},
                    "preferRemote": {"type": "boolean"},
                    "workspacePath": {"type": "string"},
                },
                "required": ["skillId"],
            },
            "_meta": app_only_meta,
        },
        {
            "name": "app_install_skill",
            "title": "Install or Update Skill",
            "description": "Install or update a skill from GitHub into global or workspace scope.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "source": {"type": "string"},
                    "skillId": {"type": "string"},
                    "scope": {
                        "type": "string",
                        "enum": ["global", "global_agy", "workspace"],
                    },
                    "workspacePath": {"type": "string"},
                },
                "required": ["source", "skillId"],
            },
            "_meta": app_only_meta,
        },
        {
            "name": "app_uninstall_skill",
            "title": "Uninstall Skill",
            "description": "Remove an installed skill directory and update .skill-lock.json.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "skillId": {"type": "string"},
                    "scope": {
                        "type": "string",
                        "enum": ["global", "global_agy", "workspace"],
                    },
                    "workspacePath": {"type": "string"},
                },
                "required": ["skillId"],
            },
            "_meta": app_only_meta,
        },
    ]


class SkillDeckMcpServer:
    def __init__(self, manager: SkillsManager) -> None:
        self.manager = manager
        self.tools = build_tools_manifest()

    def _build_fast_initial_state(
        self, query: str = "", tab: str = "discover", workspace_path: Optional[str] = None, live: bool = False
    ) -> Dict[str, Any]:
        installed = self.manager.list_installed(workspace_path=workspace_path)
        installed_by_slug = {item["skillId"]: item for item in installed}

        if query or live:
            registry = self.manager.search_registry(query=query, limit=30, workspace_path=workspace_path)
        else:
            # Instant boot path: check warm cache first; otherwise serve seed immediately and let UI hydrate live
            cache_file = self.manager._cache_file("leaderboard", "top_v1")
            raw_list = SEED_LEADERBOARD
            source_mode = "seed-instant"
            if cache_file.exists():
                try:
                    cached = json.loads(cache_file.read_text(encoding="utf-8"))
                    if cached.get("skills"):
                        raw_list = cached["skills"][:30]
                        source_mode = "cache"
                except Exception:
                    pass

            skills_out = []
            for idx, item in enumerate(raw_list[:30], start=1):
                sid = item.get("skillId") or item.get("name") or ""
                src = item.get("source") or ""
                loc = installed_by_slug.get(sid)
                skills_out.append(
                    {
                        "rank": idx,
                        "id": item.get("id") or f"{src}/{sid}",
                        "source": src,
                        "skillId": sid,
                        "name": item.get("name") or sid,
                        "installs": int(item.get("installs") or 0),
                        "installed": loc is not None,
                        "installedScope": loc["scope"] if loc else None,
                        "installedPath": loc["localPath"] if loc else None,
                        "description": loc["description"] if loc else "",
                        "skillsShUrl": f"https://www.skills.sh/{src}/{sid}" if src else "https://www.skills.sh",
                        "githubUrl": f"https://github.com/{src}" if src else "",
                    }
                )
            registry = {
                "query": "",
                "count": len(skills_out),
                "sourceMode": source_mode,
                "skills": skills_out,
                "installedCount": len(installed),
            }

        ws_effective = workspace_path or (str(self.manager.workspace_dir).replace("\\", "/") if self.manager.workspace_dir else "")
        scopes = [
            {
                "id": "global",
                "label": "Global (~/.agents/skills)",
                "path": str(self.manager.global_agents_root).replace("\\", "/"),
                "available": True,
            },
            {
                "id": "global_agy",
                "label": "Antigravity Global (~/.gemini/config/skills)",
                "path": str(self.manager.global_agy_root).replace("\\", "/"),
                "available": True,
            },
        ]
        if ws_effective and Path(ws_effective).exists():
            scopes.append(
                {
                    "id": "workspace",
                    "label": f"Workspace ({Path(ws_effective).name}/.agents/skills)",
                    "path": str(Path(ws_effective) / ".agents" / "skills").replace("\\", "/"),
                    "available": True,
                }
            )

        return {
            "tab": tab if tab in ("discover", "installed") else "discover",
            "query": query,
            "workspacePath": ws_effective,
            "scopes": scopes,
            "installed": installed,
            "registry": registry,
        }

    def _tool_result(self, text: str, structured: Dict[str, Any], is_error: bool = False) -> Dict[str, Any]:
        res: Dict[str, Any] = {
            "content": [{"type": "text", "text": text}],
            "structuredContent": structured,
        }
        if is_error:
            res["isError"] = True
        return res

    def handle_call_tool(self, name: str, arguments: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        args = arguments or {}
        ws = args.get("workspacePath") or None

        try:
            if name == "open_skilldeck":
                query = str(args.get("query") or "").strip()
                tab = str(args.get("tab") or "discover").strip()
                state = self._build_fast_initial_state(
                    query=query, tab=tab, workspace_path=ws, live=bool(query)
                )
                inst_names = ", ".join(s["skillId"] for s in state["installed"][:8]) or "none"
                summary = (
                    f"Opened SkillDeck ({len(state['installed'])} local skills installed: {inst_names}; "
                    f"showing {state['registry']['count']} skills.sh entries"
                    + (f" for query '{query}'" if query else "")
                    + ")."
                )
                return self._tool_result(summary, state)

            if name == "app_get_state":
                query = str(args.get("query") or "").strip()
                live = bool(args.get("refreshLive", True))
                state = self._build_fast_initial_state(query=query, workspace_path=ws, live=live)
                return self._tool_result("Loaded SkillDeck state.", state)

            if name == "app_search_skills":
                query = str(args.get("query") or "").strip()
                limit = int(args.get("limit") or 30)
                registry = self.manager.search_registry(query=query, limit=limit, workspace_path=ws)
                installed = self.manager.list_installed(workspace_path=ws)
                return self._tool_result(
                    f"Found {registry['count']} skills.",
                    {"registry": registry, "installed": installed},
                )

            if name == "app_preview_skill":
                preview = self.manager.preview_skill(
                    skill_id=str(args.get("skillId") or ""),
                    source=str(args.get("source") or ""),
                    scope=args.get("scope") or None,
                    prefer_remote=bool(args.get("preferRemote", False)),
                    workspace_path=ws,
                )
                return self._tool_result(f"Loaded SKILL.md for {preview['skillId']}.", {"preview": preview})

            if name == "app_install_skill":
                outcome = self.manager.install_skill(
                    source=str(args.get("source") or ""),
                    skill_id=str(args.get("skillId") or ""),
                    scope=str(args.get("scope") or "global"),
                    workspace_path=ws,
                )
                installed = self.manager.list_installed(workspace_path=ws)
                return self._tool_result(
                    f"Installed {outcome['skillId']} to {outcome['localPath']}.",
                    {"install": outcome, "installed": installed},
                )

            if name == "app_uninstall_skill":
                outcome = self.manager.uninstall_skill(
                    skill_id=str(args.get("skillId") or ""),
                    scope=str(args.get("scope") or "global"),
                    workspace_path=ws,
                )
                installed = self.manager.list_installed(workspace_path=ws)
                return self._tool_result(
                    f"Removed {outcome['skillId']} from {outcome['removedPath']}.",
                    {"uninstall": outcome, "installed": installed},
                )

            return self._tool_result(
                f"Unknown tool: {name}",
                {"ok": False, "error": f"Unknown tool: {name}"},
                is_error=True,
            )
        except Exception as exc:
            sys.stderr.write(f"[skilldeck] tool error ({name}): {exc}\n{traceback.format_exc()}\n")
            return self._tool_result(
                f"Error in {name}: {exc}",
                {"ok": False, "error": str(exc)},
                is_error=True,
            )

    def handle_message(self, msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not isinstance(msg, dict):
            return None

        msg_id = msg.get("id")
        has_id = "id" in msg and msg_id is not None
        method = msg.get("method", "")
        params = msg.get("params") or {}

        if method == "initialize":
            req_proto = str(params.get("protocolVersion") or "")
            proto = req_proto if req_proto in SUPPORTED_PROTOCOLS else "2025-06-18"
            if not has_id:
                return None
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": proto,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                    },
                    "serverInfo": {
                        "name": SERVER_NAME,
                        "version": SERVER_VERSION,
                    },
                },
            }

        if method.startswith("notifications/"):
            return None

        if method == "ping":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}} if has_id else None

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": self.tools}} if has_id else None

        if method == "tools/call":
            if not has_id:
                return None
            t_name = str(params.get("name") or "")
            t_args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
            result = self.handle_call_tool(t_name, t_args)
            return {"jsonrpc": "2.0", "id": msg_id, "result": result}

        if method == "resources/list":
            if not has_id:
                return None
            resources = [
                {
                    "uri": APP_URI,
                    "name": "SkillDeck — skills.sh Visual Manager",
                    "description": "Interactive UI for browsing skills.sh and managing local Agent Skills.",
                    "mimeType": "text/html;profile=mcp-app",
                    "_meta": {"ui": {"prefersBorder": False}},
                }
            ]
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"resources": resources}}

        if method == "resources/templates/list":
            if not has_id:
                return None
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"resourceTemplates": []}}

        if method == "resources/read":
            if not has_id:
                return None
            uri = str(params.get("uri") or "")
            if uri == APP_URI:
                html_path = get_app_html_path()
                if not html_path.exists():
                    return {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "error": {
                            "code": -32603,
                            "message": f"SkillDeck UI bundle missing at {html_path}. Run python scripts/build_ui.py.",
                        },
                    }
                html_text = html_path.read_text(encoding="utf-8")
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "contents": [
                            {
                                "uri": APP_URI,
                                "mimeType": "text/html;profile=mcp-app",
                                "text": html_text,
                                "_meta": {"ui": {"prefersBorder": False}},
                            }
                        ]
                    },
                }
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32602, "message": f"Unknown resource URI: {uri}"},
            }

        if method == "prompts/list":
            if not has_id:
                return None
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"prompts": []}}

        if has_id:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description="SkillDeck MCP App Server")
    parser.add_argument("--data-dir", default="", help="Persistent plugin data directory")
    parser.add_argument("--workspace-dir", default="", help="Optional default workspace path")
    args = parser.parse_args()

    data_dir = Path(args.data_dir) if args.data_dir else None
    ws_dir: Optional[Path] = Path(args.workspace_dir) if args.workspace_dir else None
    if ws_dir is None:
        cwd = Path.cwd()
        if (cwd / ".git").exists() or (cwd / ".agents").exists():
            ws_dir = cwd

    manager = SkillsManager(data_dir=data_dir, workspace_dir=ws_dir)
    server = SkillDeckMcpServer(manager=manager)

    stdin_utf8 = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")
    stdout_utf8 = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)

    for raw_line in stdin_utf8:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
            stdout_utf8.write(json.dumps(err_resp, ensure_ascii=False) + "\n")
            stdout_utf8.flush()
            continue

        resp = server.handle_message(msg)
        if resp is not None:
            stdout_utf8.write(json.dumps(resp, ensure_ascii=False) + "\n")
            stdout_utf8.flush()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
