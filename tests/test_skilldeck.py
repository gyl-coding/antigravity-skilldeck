from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.main import APP_URI, SkillDeckMcpServer  # noqa: E402
from server.skills_service import (  # noqa: E402
    SkillsManager,
    compute_budget_metrics,
    parse_frontmatter,
    validate_repo,
    validate_slug,
)


class SkillDeckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="skilldeck_test_"))
        self.mgr = SkillsManager(data_dir=self.tmp / "data", workspace_dir=self.tmp / "ws")
        # Redirect global roots into temp dir so tests never touch real user home
        self.mgr.global_agents_root = self.tmp / "home_agents" / "skills"
        self.mgr.global_lock_path = self.tmp / "home_agents" / ".skill-lock.json"
        self.mgr.global_agy_root = self.tmp / "home_gemini" / "skills"
        (self.tmp / "ws").mkdir(parents=True, exist_ok=True)
        self.server = SkillDeckMcpServer(self.mgr)

    def tearDown(self) -> None:
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def test_frontmatter_and_budget_tiers(self) -> None:
        sample = (
            "---\n"
            "name: demo-skill\n"
            "description: >-\n"
            "  First folded line\n"
            "  second folded line.\n"
            "---\n\n"
            "# Demo\nHello world.\n"
        )
        meta, body = parse_frontmatter(sample)
        self.assertEqual(meta["name"], "demo-skill")
        self.assertEqual(meta["description"], "First folded line second folded line.")
        self.assertTrue(body.startswith("# Demo"))

        optimal = compute_budget_metrics(sample)
        self.assertEqual(optimal["status"], "optimal")

        chunked = compute_budget_metrics("---\nname: mid\ndescription: ok\n---\n" + ("a" * 26_000))
        self.assertEqual(chunked["status"], "chunked")

        oversized = compute_budget_metrics("---\nname: big\ndescription: ok\n---\n" + ("a" * 48_000))
        self.assertEqual(oversized["status"], "oversized")

    def test_input_validation_blocks_traversal(self) -> None:
        self.assertEqual(validate_slug("frontend-design"), "frontend-design")
        with self.assertRaises(ValueError):
            validate_slug("../evil")
        with self.assertRaises(ValueError):
            validate_slug("a/b")

        self.assertEqual(validate_repo("anthropics/skills"), "anthropics/skills")
        self.assertEqual(validate_repo("https://github.com/vercel-labs/skills.git"), "vercel-labs/skills")
        with self.assertRaises(ValueError):
            validate_repo("../../etc")

    def test_local_lifecycle_and_lockfile(self) -> None:
        skill_dir = self.mgr.global_agents_root / "custom-local"
        skill_dir.mkdir(parents=True, exist_ok=True)
        (skill_dir / "SKILL.md").write_text(
            "---\nname: custom-local\ndescription: Local test skill\n---\n# Body\n",
            encoding="utf-8",
        )
        self.mgr._write_lockfile(
            {
                "version": 3,
                "skills": {
                    "custom-local": {
                        "source": "acme/skills",
                        "sourceType": "github",
                        "sourceUrl": "https://github.com/acme/skills.git",
                        "skillPath": "skills/custom-local/SKILL.md",
                        "skillFolderHash": "deadbeef",
                    }
                },
            }
        )

        installed = self.mgr.list_installed()
        self.assertEqual(len(installed), 1)
        self.assertEqual(installed[0]["skillId"], "custom-local")
        self.assertEqual(installed[0]["source"], "acme/skills")

        preview_resp = self.server.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {"name": "app_preview_skill", "arguments": {"skillId": "custom-local"}},
            }
        )
        assert preview_resp is not None
        preview = preview_resp["result"]["structuredContent"]["preview"]
        self.assertEqual(preview["origin"], "local")
        self.assertIn("# Body", preview["body"])

        self.mgr.uninstall_skill("custom-local", scope="global")
        self.assertEqual(len(self.mgr.list_installed()), 0)
        lock_after = json.loads(self.mgr.global_lock_path.read_text(encoding="utf-8"))
        self.assertNotIn("custom-local", lock_after["skills"])

    def test_mcp_app_protocol_and_bundle_integrity(self) -> None:
        init_resp = self.server.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-06-18"},
            }
        )
        assert init_resp is not None
        caps = init_resp["result"]["capabilities"]
        self.assertIn("tools", caps)
        self.assertIn("resources", caps)

        tools_resp = self.server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        assert tools_resp is not None
        tools = {t["name"]: t for t in tools_resp["result"]["tools"]}
        self.assertIn("open_skilldeck", tools)
        open_meta = tools["open_skilldeck"]["_meta"]
        self.assertEqual(open_meta["ui"]["resourceUri"], APP_URI)
        entrypoints = open_meta["com.google.antigravity/ui"]["entrypoints"]
        self.assertEqual({e["type"] for e in entrypoints}, {"aux_pane", "global"})
        self.assertEqual(tools["app_search_skills"]["_meta"]["ui"]["visibility"], ["app"])

        # Empty arguments launch (as triggered by sidebar / aux_pane '+' entrypoint)
        open_call = self.server.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "open_skilldeck", "arguments": {}},
            }
        )
        assert open_call is not None
        self.assertFalse(open_call["result"].get("isError", False))
        self.assertGreater(len(open_call["result"]["structuredContent"]["registry"]["skills"]), 0)

        # Resource read verifies single-file HTML bundle under 10 MiB with valid MIME
        read_resp = self.server.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "resources/read",
                "params": {"uri": APP_URI},
            }
        )
        assert read_resp is not None
        contents = read_resp["result"]["contents"][0]
        self.assertEqual(contents["mimeType"], "text/html;profile=mcp-app")
        html = contents["text"]
        self.assertIn("window.__MCP_EXT_APPS__", html)
        self.assertLess(len(html.encode("utf-8")), 10 * 1024 * 1024)
        # Ensure only one closing </script> tag exists at the very end
        self.assertEqual(html.lower().count("</script>"), 1)


if __name__ == "__main__":
    unittest.main()
