from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Prefer IPv4 when resolving hosts to avoid Windows dual-stack timeouts against edge CDNs.
_ORIG_GETADDRINFO = socket.getaddrinfo


def _ipv4_preferred_getaddrinfo(*args: Any, **kwargs: Any) -> Any:
    res = _ORIG_GETADDRINFO(*args, **kwargs)
    ipv4 = [item for item in res if item[0] == socket.AF_INET]
    return ipv4 if ipv4 else res


socket.getaddrinfo = _ipv4_preferred_getaddrinfo  # type: ignore[assignment]

USER_AGENT = "Antigravity-SkillDeck/0.1.0 (+https://www.skills.sh)"
PRELOAD_LIMIT_BYTES = 24_000
READ_LIMIT_BYTES = 46_080
READ_LIMIT_LINES = 800

SLUG_RE = re.compile(r"^[A-Za-z0-9._-]+$")
REPO_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")

# Curated seed leaderboard used for instant initial load & offline resilience.
SEED_LEADERBOARD: List[Dict[str, Any]] = [
    {
        "id": "vercel-labs/skills/find-skills",
        "source": "vercel-labs/skills",
        "skillId": "find-skills",
        "name": "find-skills",
        "installs": 1490000,
        "category": "ecosystem",
    },
    {
        "id": "vercel-labs/agent-skills/vercel-react-best-practices",
        "source": "vercel-labs/agent-skills",
        "skillId": "vercel-react-best-practices",
        "name": "vercel-react-best-practices",
        "installs": 1360000,
        "category": "react",
    },
    {
        "id": "anthropics/skills/frontend-design",
        "source": "anthropics/skills",
        "skillId": "frontend-design",
        "name": "frontend-design",
        "installs": 1237437,
        "category": "design",
    },
    {
        "id": "vercel-labs/agent-skills/web-design-guidelines",
        "source": "vercel-labs/agent-skills",
        "skillId": "web-design-guidelines",
        "name": "web-design-guidelines",
        "installs": 1085000,
        "category": "design",
    },
    {
        "id": "remotion-dev/skills/remotion-best-practices",
        "source": "remotion-dev/skills",
        "skillId": "remotion-best-practices",
        "name": "remotion-best-practices",
        "installs": 540000,
        "category": "media",
    },
    {
        "id": "anthropics/skills/skill-creator",
        "source": "anthropics/skills",
        "skillId": "skill-creator",
        "name": "skill-creator",
        "installs": 420000,
        "category": "ecosystem",
    },
    {
        "id": "anthropics/skills/mcp-builder",
        "source": "anthropics/skills",
        "skillId": "mcp-builder",
        "name": "mcp-builder",
        "installs": 365000,
        "category": "mcp",
    },
    {
        "id": "anthropics/skills/webapp-testing",
        "source": "anthropics/skills",
        "skillId": "webapp-testing",
        "name": "webapp-testing",
        "installs": 310000,
        "category": "testing",
    },
    {
        "id": "anthropics/skills/pdf",
        "source": "anthropics/skills",
        "skillId": "pdf",
        "name": "pdf",
        "installs": 295000,
        "category": "docs",
    },
    {
        "id": "anthropics/skills/docx",
        "source": "anthropics/skills",
        "skillId": "docx",
        "name": "docx",
        "installs": 265000,
        "category": "docs",
    },
    {
        "id": "anthropics/skills/xlsx",
        "source": "anthropics/skills",
        "skillId": "xlsx",
        "name": "xlsx",
        "installs": 248000,
        "category": "docs",
    },
    {
        "id": "anthropics/skills/pptx",
        "source": "anthropics/skills",
        "skillId": "pptx",
        "name": "pptx",
        "installs": 230000,
        "category": "docs",
    },
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def parse_frontmatter(markdown_text: str) -> Tuple[Dict[str, str], str]:
    """Parse simple YAML frontmatter without external dependencies."""
    text = markdown_text.lstrip("\ufeff")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text

    end_idx = -1
    for idx in range(1, min(len(lines), 120)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx == -1:
        return {}, text

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :]).lstrip("\r\n")
    meta: Dict[str, str] = {}
    current_key: Optional[str] = None
    block_mode: Optional[str] = None
    block_buf: List[str] = []

    def flush_block() -> None:
        nonlocal current_key, block_mode, block_buf
        if current_key is not None and block_mode is not None:
            if block_mode.startswith(">"):
                meta[current_key] = " ".join(s.strip() for s in block_buf if s.strip())
            else:
                meta[current_key] = "\n".join(block_buf).strip()
        current_key = None
        block_mode = None
        block_buf = []

    for raw in fm_lines:
        if block_mode is not None:
            if raw.startswith(" ") or raw.startswith("\t") or not raw.strip():
                block_buf.append(raw.strip())
                continue
            flush_block()

        if ":" not in raw or raw.lstrip().startswith("#"):
            continue
        key_part, val_part = raw.split(":", 1)
        key = key_part.strip()
        val = val_part.strip()
        if not key:
            continue
        if val in (">", ">-", "|", "|-"):
            current_key = key
            block_mode = val
            block_buf = []
        else:
            if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
                val = val[1:-1]
            meta[key] = val

    flush_block()
    return meta, body


def compute_budget_metrics(markdown_text: str) -> Dict[str, Any]:
    meta, body = parse_frontmatter(markdown_text)
    total_bytes = len(markdown_text.encode("utf-8"))
    body_bytes = len(body.encode("utf-8"))
    line_count = len(markdown_text.splitlines())
    approx_tokens = max(1, round(total_bytes / 4))

    if body_bytes <= PRELOAD_LIMIT_BYTES and line_count <= READ_LIMIT_LINES:
        status = "optimal"
        label = "Fits preload & single read"
    elif total_bytes <= READ_LIMIT_BYTES and line_count <= READ_LIMIT_LINES:
        status = "chunked"
        label = "Fits single on-demand read (>24 KB preload)"
    else:
        status = "oversized"
        label = "Exceeds single-read ceiling (45 KiB / 800 lines)"

    preload_pct = min(100, round((body_bytes / PRELOAD_LIMIT_BYTES) * 100, 1))
    read_pct = min(100, round((total_bytes / READ_LIMIT_BYTES) * 100, 1))

    return {
        "name": meta.get("name", ""),
        "description": meta.get("description", ""),
        "license": meta.get("license", ""),
        "totalBytes": total_bytes,
        "bodyBytes": body_bytes,
        "lineCount": line_count,
        "approxTokens": approx_tokens,
        "preloadLimitBytes": PRELOAD_LIMIT_BYTES,
        "readLimitBytes": READ_LIMIT_BYTES,
        "readLimitLines": READ_LIMIT_LINES,
        "preloadPercent": preload_pct,
        "readPercent": read_pct,
        "status": status,
        "statusLabel": label,
    }


def validate_slug(value: str, field_name: str = "skillId") -> str:
    cleaned = (value or "").strip()
    if not cleaned or cleaned in (".", "..") or not SLUG_RE.match(cleaned):
        raise ValueError(f"Invalid {field_name}: {value!r}")
    return cleaned


def validate_repo(value: str) -> str:
    cleaned = (value or "").strip().strip("/")
    if cleaned.startswith("https://github.com/"):
        cleaned = cleaned[len("https://github.com/") :].strip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]
    if not REPO_RE.match(cleaned) or ".." in cleaned:
        raise ValueError(f"Invalid GitHub repository source: {value!r}")
    return cleaned


class SkillsManager:
    def __init__(self, data_dir: Optional[Path] = None, workspace_dir: Optional[Path] = None) -> None:
        self.home = Path.home()
        self.global_agents_root = self.home / ".agents" / "skills"
        self.global_lock_path = self.home / ".agents" / ".skill-lock.json"
        self.global_agy_root = self.home / ".gemini" / "config" / "skills"
        self.workspace_dir = workspace_dir
        self.data_dir = data_dir or (self.home / ".gemini" / "antigravity" / "plugin_data" / "skilldeck")
        self.cache_dir = self.data_dir / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    # -------------------------
    # HTTP & Cache helpers
    # -------------------------
    def _cache_file(self, namespace: str, key: str) -> Path:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:20]
        return self.cache_dir / f"{namespace}_{digest}.json"

    def _http_get(self, url: str, timeout: float = 7.0, accept: str = "*/*") -> bytes:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": accept,
            },
        )
        last_err: Optional[Exception] = None
        for attempt in range(2):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return resp.read()
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    raise
                last_err = exc
            except Exception as exc:
                last_err = exc
            if attempt == 0:
                time.sleep(0.25)
        assert last_err is not None
        raise last_err

    # -------------------------
    # Local skills & lockfile
    # -------------------------
    def _read_lockfile(self) -> Dict[str, Any]:
        if not self.global_lock_path.exists():
            return {"version": 3, "skills": {}}
        try:
            return json.loads(self.global_lock_path.read_text(encoding="utf-8"))
        except Exception:
            return {"version": 3, "skills": {}}

    def _write_lockfile(self, lock_data: Dict[str, Any]) -> None:
        self.global_lock_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.global_lock_path.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(lock_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(str(tmp_path), str(self.global_lock_path))

    def _resolve_scope_root(self, scope: str, workspace_path: Optional[str] = None) -> Path:
        if scope == "global":
            return self.global_agents_root
        if scope == "global_agy":
            return self.global_agy_root
        if scope == "workspace":
            ws = Path(workspace_path) if workspace_path else self.workspace_dir
            if not ws or not ws.exists():
                raise ValueError("No valid workspace directory available for workspace scope.")
            return ws / ".agents" / "skills"
        raise ValueError(f"Unsupported scope: {scope!r}")

    def list_installed(self, workspace_path: Optional[str] = None) -> List[Dict[str, Any]]:
        lock = self._read_lockfile().get("skills", {})
        scopes: List[Tuple[str, str, Path]] = [
            ("global", "Global (~/.agents/skills)", self.global_agents_root),
            ("global_agy", "Antigravity Global (~/.gemini/config/skills)", self.global_agy_root),
        ]
        ws = Path(workspace_path) if workspace_path else self.workspace_dir
        if ws and ws.exists():
            scopes.insert(0, ("workspace", f"Workspace ({ws.name})", ws / ".agents" / "skills"))

        installed: List[Dict[str, Any]] = []
        for scope_key, scope_label, root in scopes:
            if not root.exists():
                continue
            for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
                if not entry.is_dir():
                    continue
                skill_md = entry / "SKILL.md"
                if not skill_md.exists():
                    continue
                try:
                    raw = skill_md.read_text(encoding="utf-8", errors="replace")
                except Exception:
                    continue
                budget = compute_budget_metrics(raw)
                lock_entry = lock.get(entry.name, {}) if scope_key == "global" else {}
                files = [
                    str(p.relative_to(entry)).replace("\\", "/")
                    for p in sorted(entry.rglob("*"))
                    if p.is_file() and ".git" not in p.parts
                ]
                mtime_iso = datetime.fromtimestamp(skill_md.stat().st_mtime, tz=timezone.utc).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                )
                source = lock_entry.get("source", "")
                skill_id = entry.name
                installed.append(
                    {
                        "id": f"{source}/{skill_id}" if source else f"local/{skill_id}",
                        "skillId": skill_id,
                        "name": budget["name"] or skill_id,
                        "description": budget["description"] or "No description in YAML frontmatter.",
                        "source": source or "local",
                        "sourceUrl": lock_entry.get("sourceUrl", f"https://github.com/{source}" if source else ""),
                        "skillPath": lock_entry.get("skillPath", ""),
                        "skillFolderHash": lock_entry.get("skillFolderHash", ""),
                        "scope": scope_key,
                        "scopeLabel": scope_label,
                        "localPath": str(entry).replace("\\", "/"),
                        "skillMdPath": str(skill_md).replace("\\", "/"),
                        "updatedAt": lock_entry.get("updatedAt") or mtime_iso,
                        "files": files,
                        "fileCount": len(files),
                        "budget": budget,
                        "installed": True,
                    }
                )
        return installed

    # -------------------------
    # Remote search & leaderboard
    # -------------------------
    def search_registry(
        self, query: str = "", limit: int = 30, workspace_path: Optional[str] = None
    ) -> Dict[str, Any]:
        installed_list = self.list_installed(workspace_path=workspace_path)
        installed_by_slug: Dict[str, Dict[str, Any]] = {}
        for item in installed_list:
            # Prefer workspace override or first match
            installed_by_slug.setdefault(item["skillId"], item)

        q = (query or "").strip()
        limit = max(1, min(int(limit or 30), 60))

        if not q:
            items = self._get_leaderboard(limit=limit)
            source_mode = items["sourceMode"]
            raw_skills = items["skills"]
        else:
            # skills.sh search works best with 2+ characters; pad 1-char queries gently or search live
            effective_q = q if len(q) >= 2 else f"{q} "
            cache_file = self._cache_file("search", f"{q.lower()}:{limit}")
            raw_skills = []
            source_mode = "live"

            if cache_file.exists() and (time.time() - cache_file.stat().st_mtime) < 900:
                try:
                    cached = json.loads(cache_file.read_text(encoding="utf-8"))
                    raw_skills = cached.get("skills", [])
                    source_mode = "cache"
                except Exception:
                    raw_skills = []

            if not raw_skills:
                url = (
                    "https://www.skills.sh/api/search?"
                    + urllib.parse.urlencode({"q": effective_q.strip(), "limit": limit})
                )
                try:
                    payload = json.loads(
                        self._http_get(url, timeout=7.0, accept="application/json").decode("utf-8")
                    )
                    raw_skills = payload.get("skills", [])
                    cache_file.write_text(
                        json.dumps({"query": q, "skills": raw_skills}, ensure_ascii=False), encoding="utf-8"
                    )
                    source_mode = "live"
                except Exception as exc:
                    # Fallback to stale cache or seed filtering
                    if cache_file.exists():
                        try:
                            raw_skills = json.loads(cache_file.read_text(encoding="utf-8")).get("skills", [])
                            source_mode = "stale-cache"
                        except Exception:
                            raw_skills = []
                    if not raw_skills:
                        ql = q.lower()
                        raw_skills = [
                            s
                            for s in SEED_LEADERBOARD
                            if ql in s["name"].lower() or ql in s["source"].lower() or ql in s.get("category", "")
                        ]
                        source_mode = f"seed-fallback ({exc})"

        enriched = []
        for idx, item in enumerate(raw_skills[:limit], start=1):
            skill_id = item.get("skillId") or item.get("name") or ""
            source = item.get("source") or ""
            local_match = installed_by_slug.get(skill_id)
            enriched.append(
                {
                    "rank": idx,
                    "id": item.get("id") or f"{source}/{skill_id}",
                    "source": source,
                    "skillId": skill_id,
                    "name": item.get("name") or skill_id,
                    "installs": int(item.get("installs") or 0),
                    "installed": local_match is not None,
                    "installedScope": local_match["scope"] if local_match else None,
                    "installedPath": local_match["localPath"] if local_match else None,
                    "description": local_match["description"] if local_match else "",
                    "skillsShUrl": f"https://www.skills.sh/{source}/{skill_id}" if source else "https://www.skills.sh",
                    "githubUrl": f"https://github.com/{source}" if source else "",
                }
            )

        return {
            "query": q,
            "count": len(enriched),
            "sourceMode": source_mode,
            "skills": enriched,
            "installedCount": len(installed_list),
        }

    def _get_leaderboard(self, limit: int = 30) -> Dict[str, Any]:
        cache_file = self._cache_file("leaderboard", "top_v1")
        if cache_file.exists() and (time.time() - cache_file.stat().st_mtime) < 1800:
            try:
                cached = json.loads(cache_file.read_text(encoding="utf-8"))
                if cached.get("skills"):
                    return {"skills": cached["skills"][:limit], "sourceMode": "cache"}
            except Exception:
                pass

        # Aggregate top queries from skills.sh to surface genuine highest-install leaderboard items
        merged: Dict[str, Dict[str, Any]] = {item["id"]: dict(item) for item in SEED_LEADERBOARD}
        live_ok = False
        for probe in ("skills", "design", "react", "mcp"):
            url = "https://www.skills.sh/api/search?" + urllib.parse.urlencode({"q": probe, "limit": 20})
            try:
                payload = json.loads(
                    self._http_get(url, timeout=4.5, accept="application/json").decode("utf-8")
                )
                for s in payload.get("skills", []):
                    sid = s.get("id")
                    if sid:
                        merged[sid] = s
                        live_ok = True
            except Exception:
                continue

        ranked = sorted(merged.values(), key=lambda x: int(x.get("installs") or 0), reverse=True)
        if live_ok:
            try:
                cache_file.write_text(json.dumps({"skills": ranked[:80]}, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass
        return {"skills": ranked[:limit], "sourceMode": "live" if live_ok else "seed"}

    # -------------------------
    # Remote & Local SKILL.md Preview
    # -------------------------
    def _resolve_remote_skill_md(self, repo: str, skill_id: str) -> Tuple[str, str]:
        """Return (relative_skill_md_path, markdown_content) from GitHub."""
        cache_file = self._cache_file("preview", f"{repo}:{skill_id}")
        if cache_file.exists() and (time.time() - cache_file.stat().st_mtime) < 1800:
            try:
                cached = json.loads(cache_file.read_text(encoding="utf-8"))
                if cached.get("content"):
                    return cached["path"], cached["content"]
            except Exception:
                pass

        candidates = [
            f"skills/{skill_id}/SKILL.md",
            f"{skill_id}/SKILL.md",
            f".agents/skills/{skill_id}/SKILL.md",
            f".claude/skills/{skill_id}/SKILL.md",
            "SKILL.md",
        ]

        for rel_path in candidates:
            raw_url = f"https://raw.githubusercontent.com/{repo}/HEAD/{rel_path}"
            try:
                content = self._http_get(raw_url, timeout=6.5, accept="text/plain").decode("utf-8", errors="replace")
                if content.strip():
                    # If root SKILL.md was matched, verify name matches or there was no subfolder
                    cache_file.write_text(
                        json.dumps({"path": rel_path, "content": content}, ensure_ascii=False), encoding="utf-8"
                    )
                    return rel_path, content
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    continue
            except Exception:
                continue

        # Fallback: query GitHub Trees API to locate nested <skill_id>/SKILL.md inside monorepos
        tree_url = f"https://api.github.com/repos/{repo}/git/trees/HEAD?recursive=1"
        tree_data = json.loads(self._http_get(tree_url, timeout=7.5, accept="application/vnd.github+json").decode("utf-8"))
        target_suffix = f"/{skill_id}/SKILL.md".lower()
        exact_root = f"{skill_id}/SKILL.md".lower()
        matched_path: Optional[str] = None
        for node in tree_data.get("tree", []):
            p = node.get("path", "")
            pl = p.lower()
            if pl == exact_root or pl.endswith(target_suffix):
                matched_path = p
                break
        if not matched_path:
            raise FileNotFoundError(f"Could not locate SKILL.md for '{skill_id}' in github.com/{repo}")

        raw_url = f"https://raw.githubusercontent.com/{repo}/HEAD/{matched_path}"
        content = self._http_get(raw_url, timeout=6.5, accept="text/plain").decode("utf-8", errors="replace")
        cache_file.write_text(
            json.dumps({"path": matched_path, "content": content}, ensure_ascii=False), encoding="utf-8"
        )
        return matched_path, content

    def preview_skill(
        self,
        skill_id: str,
        source: str = "",
        scope: Optional[str] = None,
        prefer_remote: bool = False,
        workspace_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        slug = validate_slug(skill_id)
        installed_items = self.list_installed(workspace_path=workspace_path)
        local_match: Optional[Dict[str, Any]] = None
        for item in installed_items:
            if item["skillId"] == slug and (not scope or item["scope"] == scope):
                local_match = item
                break

        if local_match and not prefer_remote:
            md_path = Path(local_match["skillMdPath"])
            content = md_path.read_text(encoding="utf-8", errors="replace")
            meta, body = parse_frontmatter(content)
            repo = local_match["source"] if local_match["source"] != "local" else source
            return {
                "skillId": slug,
                "name": meta.get("name") or slug,
                "description": meta.get("description") or "",
                "source": repo or "local",
                "origin": "local",
                "scope": local_match["scope"],
                "scopeLabel": local_match["scopeLabel"],
                "localPath": local_match["localPath"],
                "skillMdPath": local_match["skillMdPath"],
                "files": local_match["files"],
                "installed": True,
                "budget": compute_budget_metrics(content),
                "frontmatter": meta,
                "body": body,
                "rawMarkdown": content,
                "skillsShUrl": f"https://www.skills.sh/{repo}/{slug}" if repo and repo != "local" else "",
                "githubUrl": f"https://github.com/{repo}" if repo and repo != "local" else "",
            }

        repo = validate_repo(source)
        rel_path, content = self._resolve_remote_skill_md(repo, slug)
        meta, body = parse_frontmatter(content)
        return {
            "skillId": slug,
            "name": meta.get("name") or slug,
            "description": meta.get("description") or "",
            "source": repo,
            "origin": "github",
            "scope": local_match["scope"] if local_match else None,
            "scopeLabel": local_match["scopeLabel"] if local_match else None,
            "localPath": local_match["localPath"] if local_match else None,
            "skillPath": rel_path,
            "files": local_match["files"] if local_match else [rel_path.split("/")[-1]],
            "installed": local_match is not None,
            "budget": compute_budget_metrics(content),
            "frontmatter": meta,
            "body": body,
            "rawMarkdown": content,
            "skillsShUrl": f"https://www.skills.sh/{repo}/{slug}",
            "githubUrl": f"https://github.com/{repo}/blob/HEAD/{rel_path}",
        }

    # -------------------------
    # Install / Update / Remove
    # -------------------------
    def install_skill(
        self,
        source: str,
        skill_id: str,
        scope: str = "global",
        workspace_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        repo = validate_repo(source)
        slug = validate_slug(skill_id)
        target_root = self._resolve_scope_root(scope, workspace_path=workspace_path)
        target_root.mkdir(parents=True, exist_ok=True)
        dest_dir = target_root / slug

        rel_md_path, fallback_content = self._resolve_remote_skill_md(repo, slug)
        folder_in_repo = str(Path(rel_md_path).parent).replace("\\", "/")
        if folder_in_repo == ".":
            folder_in_repo = ""

        tree_hash = ""
        installed_via = "raw-http"

        # Prefer git sparse-checkout so bundled references/, scripts/, and LICENSE files are fetched intact.
        git_bin = shutil.which("git")
        tmp_base = Path(tempfile.mkdtemp(prefix="skilldeck_"))
        try:
            clone_dir = tmp_base / "repo"
            if git_bin:
                repo_url = f"https://github.com/{repo}.git"
                clone_cmd = [git_bin, "clone", "--depth", "1", "--filter=blob:none", "--sparse", repo_url, str(clone_dir)]
                proc = subprocess.run(clone_cmd, capture_output=True, text=True, timeout=45)
                if proc.returncode == 0:
                    if folder_in_repo:
                        subprocess.run(
                            [git_bin, "sparse-checkout", "set", folder_in_repo],
                            cwd=str(clone_dir),
                            capture_output=True,
                            text=True,
                            timeout=30,
                            check=False,
                        )
                        rev_spec = f"HEAD:{folder_in_repo}"
                        src_folder = clone_dir / folder_in_repo
                    else:
                        subprocess.run(
                            [git_bin, "sparse-checkout", "set", "/*"],
                            cwd=str(clone_dir),
                            capture_output=True,
                            text=True,
                            timeout=30,
                            check=False,
                        )
                        rev_spec = "HEAD"
                        src_folder = clone_dir

                    if (src_folder / "SKILL.md").exists():
                        rev_proc = subprocess.run(
                            [git_bin, "rev-parse", rev_spec],
                            cwd=str(clone_dir),
                            capture_output=True,
                            text=True,
                            timeout=10,
                        )
                        if rev_proc.returncode == 0:
                            tree_hash = rev_proc.stdout.strip()

                        stage_dest = tmp_base / "staged_skill"
                        shutil.copytree(
                            str(src_folder),
                            str(stage_dest),
                            ignore=shutil.ignore_patterns(".git", ".github"),
                        )
                        if dest_dir.exists():
                            shutil.rmtree(str(dest_dir))
                        shutil.copytree(str(stage_dest), str(dest_dir))
                        installed_via = "git-sparse"

            if installed_via != "git-sparse":
                if dest_dir.exists():
                    shutil.rmtree(str(dest_dir))
                dest_dir.mkdir(parents=True, exist_ok=True)
                (dest_dir / "SKILL.md").write_text(fallback_content, encoding="utf-8")
                tree_hash = hashlib.sha1(fallback_content.encode("utf-8")).hexdigest()
        finally:
            shutil.rmtree(str(tmp_base), ignore_errors=True)

        now_iso = utc_now_iso()
        if scope == "global":
            lock = self._read_lockfile()
            skills_map = lock.setdefault("skills", {})
            existing = skills_map.get(slug, {})
            skills_map[slug] = {
                "source": repo,
                "sourceType": "github",
                "sourceUrl": f"https://github.com/{repo}.git",
                "skillPath": rel_md_path,
                "skillFolderHash": tree_hash,
                "installedAt": existing.get("installedAt") or now_iso,
                "updatedAt": now_iso,
            }
            self._write_lockfile(lock)

        md_text = (dest_dir / "SKILL.md").read_text(encoding="utf-8", errors="replace")
        return {
            "ok": True,
            "skillId": slug,
            "source": repo,
            "scope": scope,
            "installedVia": installed_via,
            "localPath": str(dest_dir).replace("\\", "/"),
            "skillMdPath": str(dest_dir / "SKILL.md").replace("\\", "/"),
            "skillFolderHash": tree_hash,
            "budget": compute_budget_metrics(md_text),
        }

    def uninstall_skill(
        self,
        skill_id: str,
        scope: str = "global",
        workspace_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        slug = validate_slug(skill_id)
        target_root = self._resolve_scope_root(scope, workspace_path=workspace_path).resolve()
        dest_dir = (target_root / slug).resolve()
        if dest_dir.parent != target_root:
            raise ValueError("Refusing to remove directory outside designated skills root.")
        if not dest_dir.exists():
            raise FileNotFoundError(f"Skill '{slug}' is not installed in scope '{scope}'.")

        shutil.rmtree(str(dest_dir))

        if scope == "global":
            lock = self._read_lockfile()
            if slug in lock.get("skills", {}):
                del lock["skills"][slug]
                self._write_lockfile(lock)

        return {
            "ok": True,
            "skillId": slug,
            "scope": scope,
            "removedPath": str(dest_dir).replace("\\", "/"),
        }
