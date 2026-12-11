#!/usr/bin/env python3
"""
Pure-Python single-file bundler for SkillDeck MCP App.

Inlines `ui/styles.css`, `vendor/ext-apps.mjs`, and `ui/app.js` into a single
CSP-compliant `dist/app.html` (`text/html;profile=mcp-app`) without requiring Node.js.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def convert_esm_exports_to_window(sdk_code: str) -> str:
    """Replace trailing `export { a as Foo, b as Bar };` with `window.__MCP_EXT_APPS__ = { Foo: a, Bar: b };`."""
    idx = sdk_code.rfind("export{")
    if idx == -1:
        idx = sdk_code.rfind("export {")
    if idx == -1:
        raise RuntimeError("Could not locate trailing ESM export block in vendor/ext-apps.mjs")

    prefix = sdk_code[:idx]
    export_stmt = sdk_code[idx:].strip()
    m = re.match(r"^export\s*\{([^}]+)\}\s*;?\s*$", export_stmt)
    if not m:
        raise RuntimeError(f"Unexpected export syntax: {export_stmt[:120]}")

    pairs = []
    for item in m.group(1).split(","):
        part = item.strip()
        if not part:
            continue
        if " as " in part:
            local_name, exported_name = [x.strip() for x in part.split(" as ", 1)]
        else:
            local_name = exported_name = part
        pairs.append(f"{exported_name}: {local_name}")

    binding = "window.__MCP_EXT_APPS__ = {" + ", ".join(pairs) + "};\n"
    return prefix + "\n" + binding


def safe_inline_script(js_code: str) -> str:
    # Prevent accidental premature closing of <script> tag inside string literals
    return js_code.replace("</script", "<\\/script").replace("</SCRIPT", "<\\/SCRIPT")


def build() -> Path:
    template = (ROOT / "ui" / "template.html").read_text(encoding="utf-8")
    css = (ROOT / "ui" / "styles.css").read_text(encoding="utf-8")
    sdk_raw = (ROOT / "vendor" / "ext-apps.mjs").read_text(encoding="utf-8")
    app_js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")

    sdk_inlined = convert_esm_exports_to_window(sdk_raw)
    combined_js = safe_inline_script(sdk_inlined + "\n;\n" + app_js)

    html = template.replace("/*__INLINE_CSS__*/", css).replace("/*__INLINE_JS__*/", combined_js)

    out_dir = ROOT / "dist"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "app.html"
    out_file.write_text(html, encoding="utf-8")
    size_kb = len(html.encode("utf-8")) / 1024.0
    print(f"Built {out_file} ({size_kb:.1f} KB)")
    return out_file


if __name__ == "__main__":
    build()
