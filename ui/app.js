// SkillDeck UI Logic — Powered by @modelcontextprotocol/ext-apps
const {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
  applyHostFonts,
} = window.__MCP_EXT_APPS__;

const I18N = {
  zh: {
    searchPlaceholder: "搜索 skills.sh 技能（如 frontend, react, mcp, git）...",
    tabDiscover: "探索榜单",
    tabInstalled: "本地已装",
    refresh: "刷新",
    backToList: "返回技能列表",
    colSkill: "技能 / 仓库来源",
    colInstalls: "总安装量",
    colLocalScope: "安装位置",
    badgeInstalled: "已安装",
    btnInstall: "安装技能",
    btnInstalling: "正在安装...",
    btnReinstall: "同步更新",
    btnUpdating: "正在更新...",
    btnRemove: "卸载技能",
    btnRemoving: "正在卸载...",
    btnAttachChat: "附加到对话",
    btnUseInChat: "在对话中调用",
    btnCopyCli: "复制命令",
    btnCopied: "已复制",
    btnCopyMd: "复制全文",
    viewRendered: "阅读视图",
    viewRaw: "源码",
    budgetTitle: "Antigravity 上下文体积预算",
    budgetPreloadMark: "24 KB 预加载无截断线",
    budgetReadMax: "45 KiB / 800 行单次读取上限",
    statusOptimal: "预加载与单次读取均无截断",
    statusChunked: "单次按需读取正常（超 24 KB 预加载线）",
    statusOversized: "超出单次读取上限，建议拆分 references/",
    emptySearchTitle: "未找到匹配的技能",
    emptySearchHint: "请尝试更换英文关键词（如 react、design、testing、python）。",
    emptyInstalledTitle: "当前尚未安装本地技能",
    emptyInstalledHint: "切换到「探索榜单」即可一键从 skills.sh 安装公开技能。",
    selectPromptTitle: "从左侧选择一项技能查看详情",
    selectPromptHint: "支持在线预览完整 SKILL.md、检查上下文预算并一键安装或卸载。",
    loadingPreview: "正在读取 SKILL.md 内容...",
    toastInstalled: "已安装技能：",
    toastUpdated: "已同步更新技能：",
    toastRemoved: "已卸载技能：",
    toastAttached: "已附加到下一条对话消息：",
    openSkillsSh: "skills.sh 页面",
    openGithub: "GitHub 源码",
    filesIncluded: "包含文件",
    filters: [
      { label: "热门总榜", q: "" },
      { label: "Frontend & UI", q: "frontend" },
      { label: "React & Next", q: "react" },
      { label: "MCP 工具", q: "mcp" },
      { label: "自动化测试", q: "testing" },
      { label: "Python", q: "python" },
      { label: "Git 工作流", q: "git" },
      { label: "文档处理", q: "docx" },
    ],
  },
  en: {
    searchPlaceholder: "Search skills.sh registry (e.g. frontend, react, mcp, git)...",
    tabDiscover: "Discover",
    tabInstalled: "Installed",
    refresh: "Refresh",
    backToList: "Back to list",
    colSkill: "Skill / Repository",
    colInstalls: "Installs",
    colLocalScope: "Scope",
    badgeInstalled: "Installed",
    btnInstall: "Install skill",
    btnInstalling: "Installing...",
    btnReinstall: "Update skill",
    btnUpdating: "Updating...",
    btnRemove: "Remove",
    btnRemoving: "Removing...",
    btnAttachChat: "Attach to chat",
    btnUseInChat: "Invoke in chat",
    btnCopyCli: "Copy CLI",
    btnCopied: "Copied",
    btnCopyMd: "Copy SKILL.md",
    viewRendered: "Guide",
    viewRaw: "Raw SKILL.md",
    budgetTitle: "Antigravity Context Budget",
    budgetPreloadMark: "24 KB preload ceiling",
    budgetReadMax: "45 KiB / 800-line single-read ceiling",
    statusOptimal: "Fits preload & single read",
    statusChunked: "Fits single read (>24 KB preload)",
    statusOversized: "Exceeds single-read limit",
    emptySearchTitle: "No matching skills found",
    emptySearchHint: "Try another keyword such as react, design, mcp, testing, or python.",
    emptyInstalledTitle: "No local skills installed yet",
    emptyInstalledHint: "Switch to Discover to install any open skill from skills.sh in one click.",
    selectPromptTitle: "Select a skill to inspect its SKILL.md",
    selectPromptHint: "Preview instructions, check Antigravity context budget, and install or remove locally.",
    loadingPreview: "Loading SKILL.md...",
    toastInstalled: "Installed skill: ",
    toastUpdated: "Updated skill: ",
    toastRemoved: "Removed skill: ",
    toastAttached: "Attached to conversation context: ",
    openSkillsSh: "skills.sh",
    openGithub: "GitHub",
    filesIncluded: "Files",
    filters: [
      { label: "Top Leaderboard", q: "" },
      { label: "Frontend & UI", q: "frontend" },
      { label: "React & Next", q: "react" },
      { label: "MCP", q: "mcp" },
      { label: "Testing", q: "testing" },
      { label: "Python", q: "python" },
      { label: "Git", q: "git" },
      { label: "Docs & Office", q: "docx" },
    ],
  },
};

const state = {
  lang: "zh",
  tab: "discover", // 'discover' | 'installed'
  query: "",
  workspacePath: "",
  scopes: [
    { id: "global", label: "Global (~/.agents/skills)" },
    { id: "global_agy", label: "Antigravity Global (~/.gemini/config/skills)" },
  ],
  targetScope: "global",
  registrySkills: [],
  installedSkills: [],
  selectedKey: "", // skillId
  selectedItem: null,
  preview: null,
  previewLoading: false,
  previewError: "",
  docMode: "rendered", // 'rendered' | 'raw'
  busyAction: "", // '' | 'install' | 'remove' | 'search'
  mobileDetailOpen: false,
  hostCaps: {},
  connected: false,
};

let app = null;
let searchTimer = null;
let toastTimer = null;

function t(key) {
  return (I18N[state.lang] && I18N[state.lang][key]) || I18N.en[key] || key;
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatInstalls(n) {
  const num = Number(n || 0);
  if (num >= 1_000_000) return (num / 1_000_000).toFixed(2).replace(/\.00$/, "") + "M";
  if (num >= 1_000) return (num / 1_000).toFixed(1).replace(/\.0$/, "") + "K";
  return String(num);
}

function formatBytes(bytes) {
  const b = Number(bytes || 0);
  if (b < 1024) return `${b} B`;
  return `${(b / 1024).toFixed(1)} KB`;
}

function renderMarkdownSafe(md) {
  const lines = String(md || "").replace(/\r\n/g, "\n").split("\n");
  const out = [];
  let inCode = false;
  let codeBuf = [];
  let listType = null;

  const closeList = () => {
    if (listType) {
      out.push(`</${listType}>`);
      listType = null;
    }
  };

  const inlineFmt = (txt) => {
    let s = escapeHtml(txt);
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/\*([^*]+)\*/g, "<em>$1</em>");
    return s;
  };

  for (const raw of lines) {
    if (raw.trim().startsWith("```")) {
      closeList();
      if (!inCode) {
        inCode = true;
        codeBuf = [];
      } else {
        out.push(`<pre><code>${escapeHtml(codeBuf.join("\n"))}</code></pre>`);
        inCode = false;
      }
      continue;
    }
    if (inCode) {
      codeBuf.push(raw);
      continue;
    }

    const trimmed = raw.trim();
    if (!trimmed) {
      closeList();
      continue;
    }

    const hMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (hMatch) {
      closeList();
      const lvl = hMatch[1].length;
      out.push(`<h${lvl}>${inlineFmt(hMatch[2])}</h${lvl}>`);
      continue;
    }

    if (trimmed.startsWith("> ")) {
      closeList();
      out.push(`<blockquote>${inlineFmt(trimmed.slice(2))}</blockquote>`);
      continue;
    }

    const ulMatch = trimmed.match(/^[-*]\s+(.+)$/);
    if (ulMatch) {
      if (listType !== "ul") {
        closeList();
        listType = "ul";
        out.push("<ul>");
      }
      out.push(`<li>${inlineFmt(ulMatch[1])}</li>`);
      continue;
    }

    const olMatch = trimmed.match(/^\d+\.\s+(.+)$/);
    if (olMatch) {
      if (listType !== "ol") {
        closeList();
        listType = "ol";
        out.push("<ol>");
      }
      out.push(`<li>${inlineFmt(olMatch[1])}</li>`);
      continue;
    }

    closeList();
    out.push(`<p>${inlineFmt(trimmed)}</p>`);
  }

  closeList();
  if (inCode && codeBuf.length) {
    out.push(`<pre><code>${escapeHtml(codeBuf.join("\n"))}</code></pre>`);
  }
  return out.join("\n");
}

function showToast(message, isError = false) {
  const el = document.getElementById("sd-toast");
  if (!el) return;
  el.textContent = message;
  el.className = isError ? "sd-toast error" : "sd-toast";
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    el.hidden = true;
  }, 3200);
}

async function callBackend(toolName, args = {}) {
  if (!state.connected || !app) {
    throw new Error("MCP host bridge is not connected.");
  }
  const res = await app.callServerTool({
    name: toolName,
    arguments: {
      ...args,
      workspacePath: state.workspacePath || undefined,
    },
  });
  if (res?.isError) {
    const errMsg = res?.structuredContent?.error || res?.content?.[0]?.text || "Operation failed";
    throw new Error(errMsg);
  }
  return res?.structuredContent || {};
}

function openExternalUrl(url) {
  if (!url) return;
  if (state.connected && app && state.hostCaps?.openLinks) {
    app.openLink({ url }).catch(() => window.open(url, "_blank", "noopener"));
  } else {
    window.open(url, "_blank", "noopener");
  }
}

function applyServerState(data) {
  if (!data) return;
  if (Array.isArray(data.scopes) && data.scopes.length) {
    state.scopes = data.scopes;
  }
  if (typeof data.workspacePath === "string" && data.workspacePath) {
    state.workspacePath = data.workspacePath;
  }
  if (Array.isArray(data.installed)) {
    state.installedSkills = data.installed;
  }
  if (data.registry && Array.isArray(data.registry.skills)) {
    state.registrySkills = data.registry.skills;
  }
  if (typeof data.query === "string") {
    state.query = data.query;
    const input = document.getElementById("sd-search-input");
    if (input && document.activeElement !== input) {
      input.value = state.query;
    }
  }
  if (data.tab === "discover" || data.tab === "installed") {
    state.tab = data.tab;
  }
  syncInstalledFlagsOnRegistry();
  ensureSelection();
  renderAll();
}

function syncInstalledFlagsOnRegistry() {
  const bySlug = new Map();
  for (const item of state.installedSkills) {
    if (!bySlug.has(item.skillId)) bySlug.set(item.skillId, item);
  }
  state.registrySkills = state.registrySkills.map((s) => {
    const loc = bySlug.get(s.skillId);
    return {
      ...s,
      installed: Boolean(loc),
      installedScope: loc ? loc.scope : null,
      installedPath: loc ? loc.localPath : null,
      description: loc?.description || s.description || "",
    };
  });
}

function getActiveList() {
  if (state.tab === "installed") {
    const q = state.query.trim().toLowerCase();
    if (!q) return state.installedSkills;
    return state.installedSkills.filter(
      (s) =>
        s.skillId.toLowerCase().includes(q) ||
        (s.name || "").toLowerCase().includes(q) ||
        (s.source || "").toLowerCase().includes(q) ||
        (s.description || "").toLowerCase().includes(q)
    );
  }
  return state.registrySkills;
}

function ensureSelection() {
  const list = getActiveList();
  if (!list.length) {
    state.selectedItem = null;
    return;
  }
  const match = list.find((x) => x.skillId === state.selectedKey);
  if (match) {
    state.selectedItem = match;
    return;
  }
  // Auto-select first item on wide layout without forcing mobile drawer open
  state.selectedKey = list[0].skillId;
  state.selectedItem = list[0];
  loadPreviewForSelected();
}

async function selectSkill(skillId, openMobile = true) {
  const list = getActiveList();
  const found = list.find((s) => s.skillId === skillId);
  if (!found) return;
  state.selectedKey = found.skillId;
  state.selectedItem = found;
  if (openMobile) state.mobileDetailOpen = true;
  renderAll();
  await loadPreviewForSelected();
}

async function loadPreviewForSelected() {
  const item = state.selectedItem;
  if (!item || !state.connected) return;
  const targetKey = item.skillId;
  state.previewLoading = true;
  state.previewError = "";
  renderInspector();

  try {
    const data = await callBackend("app_preview_skill", {
      skillId: item.skillId,
      source: item.source && item.source !== "local" ? item.source : "",
      scope: item.scope || item.installedScope || undefined,
    });
    if (state.selectedKey === targetKey && data.preview) {
      state.preview = data.preview;
      if (data.preview.scope) {
        state.targetScope = data.preview.scope;
      }
    }
  } catch (err) {
    if (state.selectedKey === targetKey) {
      state.previewError = err.message || String(err);
    }
  } finally {
    if (state.selectedKey === targetKey) {
      state.previewLoading = false;
      renderInspector();
    }
  }
}

async function runSearch(query) {
  state.query = query;
  if (state.tab === "installed") {
    ensureSelection();
    renderAll();
    return;
  }
  if (!state.connected) return;
  state.busyAction = "search";
  renderTopControls();
  try {
    const data = await callBackend("app_search_skills", {
      query: state.query,
      limit: 35,
    });
    if (Array.isArray(data.installed)) state.installedSkills = data.installed;
    if (data.registry && Array.isArray(data.registry.skills)) {
      state.registrySkills = data.registry.skills;
    }
    syncInstalledFlagsOnRegistry();
    ensureSelection();
  } catch (err) {
    showToast(err.message || String(err), true);
  } finally {
    state.busyAction = "";
    renderAll();
  }
}

async function handleInstall(isUpdate = false) {
  const item = state.selectedItem;
  const source = state.preview?.source && state.preview.source !== "local"
    ? state.preview.source
    : item?.source;
  if (!item || !source || source === "local") return;

  state.busyAction = "install";
  renderInspector();
  try {
    const data = await callBackend("app_install_skill", {
      source,
      skillId: item.skillId,
      scope: state.targetScope,
    });
    if (Array.isArray(data.installed)) {
      state.installedSkills = data.installed;
    }
    syncInstalledFlagsOnRegistry();
    const updatedItem = getActiveList().find((s) => s.skillId === item.skillId);
    if (updatedItem) state.selectedItem = updatedItem;
    showToast((isUpdate ? t("toastUpdated") : t("toastInstalled")) + item.skillId);
    await loadPreviewForSelected();
  } catch (err) {
    showToast(err.message || String(err), true);
  } finally {
    state.busyAction = "";
    renderAll();
  }
}

async function handleUninstall() {
  const item = state.selectedItem;
  const installedRecord = state.installedSkills.find(
    (s) => s.skillId === item?.skillId && (!state.preview?.scope || s.scope === state.preview.scope)
  ) || state.installedSkills.find((s) => s.skillId === item?.skillId);

  if (!installedRecord) return;
  state.busyAction = "remove";
  renderInspector();
  try {
    const data = await callBackend("app_uninstall_skill", {
      skillId: installedRecord.skillId,
      scope: installedRecord.scope,
    });
    if (Array.isArray(data.installed)) {
      state.installedSkills = data.installed;
    }
    syncInstalledFlagsOnRegistry();
    showToast(t("toastRemoved") + installedRecord.skillId);
    if (state.tab === "installed") {
      state.selectedKey = "";
      state.preview = null;
      state.mobileDetailOpen = false;
      ensureSelection();
    } else {
      const refreshed = state.registrySkills.find((s) => s.skillId === installedRecord.skillId);
      if (refreshed) state.selectedItem = refreshed;
      await loadPreviewForSelected();
    }
  } catch (err) {
    showToast(err.message || String(err), true);
  } finally {
    state.busyAction = "";
    renderAll();
  }
}

async function handleAttachToChat() {
  if (!app || !state.hostCaps?.updateModelContext || !state.preview) return;
  const p = state.preview;
  const summary = [
    `Selected Agent Skill: ${p.name} (${p.source})`,
    p.localPath ? `Local SKILL.md: ${p.skillMdPath || p.localPath + "/SKILL.md"}` : `Registry: https://www.skills.sh/${p.source}/${p.skillId}`,
    `Description: ${p.description}`,
  ].join("\n");

  try {
    await app.updateModelContext({
      content: [
        {
          type: "text",
          text: summary,
          _meta: {
            "com.google.antigravity/ui": {
              label: `Skill: ${p.skillId}`,
            },
          },
        },
      ],
    });
    showToast(t("toastAttached") + p.skillId);
  } catch (err) {
    showToast(err.message || String(err), true);
  }
}

function copyText(text, btnEl) {
  if (!navigator.clipboard) return;
  navigator.clipboard.writeText(text).then(() => {
    if (!btnEl) return;
    const prev = btnEl.textContent;
    btnEl.textContent = t("btnCopied");
    setTimeout(() => {
      btnEl.textContent = prev;
    }, 1400);
  });
}

/* -------------------------
   DOM Renderers
   ------------------------- */
function renderTopControls() {
  const input = document.getElementById("sd-search-input");
  if (input) input.placeholder = t("searchPlaceholder");

  const clearBtn = document.getElementById("sd-search-clear");
  const kbdHint = document.getElementById("sd-search-kbd");
  if (clearBtn && kbdHint) {
    const hasQ = Boolean(state.query);
    clearBtn.hidden = !hasQ;
    kbdHint.hidden = hasQ;
  }

  const tabDiscover = document.getElementById("tab-discover");
  const tabInstalled = document.getElementById("tab-installed");
  if (tabDiscover) {
    tabDiscover.className = state.tab === "discover" ? "sd-tab active" : "sd-tab";
    tabDiscover.textContent = t("tabDiscover");
  }
  if (tabInstalled) {
    tabInstalled.className = state.tab === "installed" ? "sd-tab active" : "sd-tab";
    tabInstalled.innerHTML = `${escapeHtml(t("tabInstalled"))} <span class="sd-count-pill">${state.installedSkills.length}</span>`;
  }

  const langBtn = document.getElementById("btn-lang");
  if (langBtn) langBtn.textContent = state.lang === "zh" ? "EN" : "中文";

  const refreshBtn = document.getElementById("btn-refresh");
  if (refreshBtn) refreshBtn.title = t("refresh");

  const filterBar = document.getElementById("sd-filter-bar");
  if (filterBar) {
    filterBar.hidden = state.tab !== "discover";
    if (state.tab === "discover") {
      const filters = I18N[state.lang].filters;
      filterBar.innerHTML = filters
        .map((f) => {
          const active = state.query.trim().toLowerCase() === f.q.toLowerCase();
          return `<button type="button" class="sd-chip ${active ? "active" : ""}" data-q="${escapeHtml(f.q)}">${escapeHtml(f.label)}</button>`;
        })
        .join("");
    }
  }
}

function renderLedger() {
  const wsEl = document.getElementById("sd-workspace");
  if (wsEl) {
    wsEl.className = state.mobileDetailOpen ? "sd-workspace detail-open" : "sd-workspace";
  }

  const headerLeft = document.getElementById("sd-col-left-label");
  const headerRight = document.getElementById("sd-col-right-label");
  if (headerLeft) headerLeft.textContent = t("colSkill");
  if (headerRight) {
    headerRight.textContent = state.tab === "discover" ? t("colInstalls") : t("colLocalScope");
  }

  const listEl = document.getElementById("sd-ledger-list");
  if (!listEl) return;

  const list = getActiveList();
  if (!list.length) {
    const title = state.tab === "discover" ? t("emptySearchTitle") : t("emptyInstalledTitle");
    const hint = state.tab === "discover" ? t("emptySearchHint") : t("emptyInstalledHint");
    listEl.innerHTML = `<li class="sd-empty"><div class="sd-empty-title">${escapeHtml(title)}</div><div>${escapeHtml(hint)}</div></li>`;
    return;
  }

  const maxInstalls = Math.max(1, ...list.map((s) => Number(s.installs || 0)));
  const isDiscover = state.tab === "discover";

  listEl.innerHTML = list
    .map((item, idx) => {
      const selected = item.skillId === state.selectedKey;
      const pct = Math.max(6, Math.min(100, Math.round((Number(item.installs || 0) / maxInstalls) * 100)));
      const rankNum = item.rank || idx + 1;

      if (isDiscover) {
        return `
          <li class="sd-row ${selected ? "selected" : ""}" data-skill="${escapeHtml(item.skillId)}" tabindex="0">
            <span class="sd-rank ${rankNum <= 3 ? "top3" : ""}">${rankNum}</span>
            <div class="sd-row-main">
              <div class="sd-row-title-line">
                <span class="sd-row-name">${escapeHtml(item.name || item.skillId)}</span>
                ${item.installed ? `<span class="sd-badge-installed">${escapeHtml(t("badgeInstalled"))}</span>` : ""}
              </div>
              <div class="sd-row-source">${escapeHtml(item.source)}</div>
            </div>
            <div class="sd-row-metrics">
              <span class="sd-installs-num">${formatInstalls(item.installs)}</span>
              <div class="sd-volume-track"><div class="sd-volume-fill" style="width:${pct}%"></div></div>
            </div>
          </li>
        `;
      }

      const scopeBadge = item.scope === "workspace" ? "workspace" : item.scope === "global_agy" ? ".gemini" : ".agents";
      return `
        <li class="sd-row no-rank ${selected ? "selected" : ""}" data-skill="${escapeHtml(item.skillId)}" tabindex="0">
          <div class="sd-row-main">
            <div class="sd-row-title-line">
              <span class="sd-row-name">${escapeHtml(item.name || item.skillId)}</span>
              <span class="sd-badge-scope">${escapeHtml(scopeBadge)}</span>
            </div>
            <div class="sd-row-source">${escapeHtml(item.source)}</div>
            <div class="sd-row-desc">${escapeHtml(item.description || "")}</div>
          </div>
          <div class="sd-row-metrics">
            <span class="sd-installs-num">${item.budget ? formatBytes(item.budget.totalBytes) : ""}</span>
          </div>
        </li>
      `;
    })
    .join("");
}

function renderInspector() {
  const backBtn = document.getElementById("btn-mobile-back");
  if (backBtn) backBtn.textContent = t("backToList");

  const container = document.getElementById("sd-inspector-content");
  if (!container) return;

  const item = state.selectedItem;
  if (!item) {
    container.innerHTML = `
      <div class="sd-empty">
        <div class="sd-empty-title">${escapeHtml(t("selectPromptTitle"))}</div>
        <div>${escapeHtml(t("selectPromptHint"))}</div>
      </div>
    `;
    return;
  }

  const p = state.preview && state.preview.skillId === item.skillId ? state.preview : null;
  const sourceRepo = (p?.source && p.source !== "local" ? p.source : item.source !== "local" ? item.source : "") || "";
  const isInstalled = Boolean(
    state.installedSkills.find((s) => s.skillId === item.skillId)
  );
  const cliCmd = sourceRepo ? `npx skills add ${sourceRepo}@${item.skillId} -g -y` : "";
  const skillsShUrl = sourceRepo ? `https://www.skills.sh/${sourceRepo}/${item.skillId}` : "";
  const githubUrl = p?.githubUrl || (sourceRepo ? `https://github.com/${sourceRepo}` : "");

  const scopeOptions = state.scopes
    .map(
      (sc) =>
        `<option value="${escapeHtml(sc.id)}" ${sc.id === state.targetScope ? "selected" : ""}>${escapeHtml(sc.label)}</option>`
    )
    .join("");

  const canAttach = Boolean(state.hostCaps?.updateModelContext && p);

  // Budget block
  let budgetHtml = "";
  if (p?.budget) {
    const b = p.budget;
    const statusMap = {
      optimal: t("statusOptimal"),
      chunked: t("statusChunked"),
      oversized: t("statusOversized"),
    };
    const fillPct = Math.max(2, Math.min(100, b.readPercent || 2));
    budgetHtml = `
      <section class="sd-budget-panel">
        <div class="sd-budget-top">
          <div class="sd-budget-title">
            <span>${escapeHtml(t("budgetTitle"))}</span>
            <span class="sd-budget-status ${escapeHtml(b.status)}">${escapeHtml(statusMap[b.status] || b.statusLabel)}</span>
          </div>
          <div class="sd-budget-stats">
            ${formatBytes(b.totalBytes)} / 45.0 KB (${b.lineCount} lines, ~${b.approxTokens} tok)
          </div>
        </div>
        <div class="sd-meter-track" title="Antigravity SKILL.md size budget">
          <div class="sd-meter-fill ${escapeHtml(b.status)}" style="width:${fillPct}%"></div>
          <div class="sd-meter-marker" title="${escapeHtml(t("budgetPreloadMark"))}"></div>
        </div>
        <div class="sd-budget-legend">
          <span>| ${escapeHtml(t("budgetPreloadMark"))}</span>
          <span>${escapeHtml(t("budgetReadMax"))}</span>
        </div>
      </section>
    `;
  }

  // Document viewer block
  let docHtml = "";
  if (state.previewLoading && !p) {
    docHtml = `<div class="sd-doc-card"><div class="sd-empty">${escapeHtml(t("loadingPreview"))}</div></div>`;
  } else if (state.previewError && !p) {
    docHtml = `<div class="sd-doc-card"><div class="sd-empty"><div class="sd-empty-title">SKILL.md</div><div>${escapeHtml(state.previewError)}</div></div></div>`;
  } else if (p) {
    const bodyContent =
      state.docMode === "raw"
        ? `<pre class="sd-raw-pre">${escapeHtml(p.rawMarkdown || "")}</pre>`
        : `<article class="sd-markdown">${renderMarkdownSafe(p.body || p.rawMarkdown || "")}</article>`;

    const filesNote =
      Array.isArray(p.files) && p.files.length > 1
        ? `${t("filesIncluded")} (${p.files.length}): ${p.files.slice(0, 5).join(", ")}${p.files.length > 5 ? "..." : ""}`
        : "SKILL.md";

    docHtml = `
      <section class="sd-doc-card">
        <div class="sd-doc-bar">
          <span class="sd-doc-filename">${escapeHtml(filesNote)}</span>
          <div class="sd-controls">
            <div class="sd-tabs">
              <button type="button" class="sd-tab ${state.docMode === "rendered" ? "active" : ""}" id="btn-doc-rendered">${escapeHtml(t("viewRendered"))}</button>
              <button type="button" class="sd-tab ${state.docMode === "raw" ? "active" : ""}" id="btn-doc-raw">${escapeHtml(t("viewRaw"))}</button>
            </div>
            <button type="button" class="sd-icon-btn" id="btn-copy-md">${escapeHtml(t("btnCopyMd"))}</button>
          </div>
        </div>
        <div class="sd-doc-body">${bodyContent}</div>
      </section>
    `;
  }

  const installBtnLabel =
    state.busyAction === "install"
      ? isInstalled
        ? t("btnUpdating")
        : t("btnInstalling")
      : isInstalled
      ? t("btnReinstall")
      : t("btnInstall");

  container.innerHTML = `
    <div class="sd-inspector-sheet">
      <section class="sd-sheet-head">
        <div class="sd-sheet-title-row">
          <div>
            <h1 class="sd-sheet-title">${escapeHtml(p?.name || item.name || item.skillId)}</h1>
            <div class="sd-sheet-repo">
              <span>${escapeHtml(sourceRepo || p?.localPath || "local")}</span>
              ${skillsShUrl ? `<button type="button" class="sd-link-btn" data-url="${escapeHtml(skillsShUrl)}">${escapeHtml(t("openSkillsSh"))}</button>` : ""}
              ${githubUrl ? `<button type="button" class="sd-link-btn" data-url="${escapeHtml(githubUrl)}">${escapeHtml(t("openGithub"))}</button>` : ""}
            </div>
          </div>
          ${isInstalled ? `<span class="sd-badge-installed">${escapeHtml(t("badgeInstalled"))}</span>` : ""}
        </div>

        ${p?.description || item.description ? `<p class="sd-sheet-desc">${escapeHtml(p?.description || item.description)}</p>` : ""}

        <div class="sd-action-bar">
          ${
            sourceRepo
              ? `<select class="sd-scope-select" id="sd-scope-select" aria-label="Target scope">${scopeOptions}</select>
                 <button type="button" class="sd-btn sd-btn-primary" id="btn-install-skill" ${state.busyAction ? "disabled" : ""}>
                   ${escapeHtml(installBtnLabel)}
                 </button>`
              : ""
          }
          ${
            isInstalled
              ? `<button type="button" class="sd-btn sd-btn-danger" id="btn-remove-skill" ${state.busyAction ? "disabled" : ""}>
                   ${escapeHtml(state.busyAction === "remove" ? t("btnRemoving") : t("btnRemove"))}
                 </button>`
              : ""
          }
          ${
            canAttach
              ? `<button type="button" class="sd-btn sd-btn-secondary" id="btn-attach-chat">
                   ${escapeHtml(t("btnAttachChat"))}
                 </button>`
              : ""
          }
        </div>

        ${
          cliCmd
            ? `<div class="sd-cli-strip">
                 <span class="sd-cli-code">${escapeHtml(cliCmd)}</span>
                 <button type="button" class="sd-icon-btn" id="btn-copy-cli">${escapeHtml(t("btnCopyCli"))}</button>
               </div>`
            : ""
        }
      </section>

      ${budgetHtml}
      ${docHtml}
    </div>
  `;

  // Wire dynamic inspector listeners
  const scopeSel = document.getElementById("sd-scope-select");
  if (scopeSel) {
    scopeSel.onchange = (e) => {
      state.targetScope = e.target.value;
    };
  }
  const installBtn = document.getElementById("btn-install-skill");
  if (installBtn) {
    installBtn.onclick = () => handleInstall(isInstalled);
  }
  const removeBtn = document.getElementById("btn-remove-skill");
  if (removeBtn) {
    removeBtn.onclick = () => handleUninstall();
  }
  const attachBtn = document.getElementById("btn-attach-chat");
  if (attachBtn) {
    attachBtn.onclick = () => handleAttachToChat();
  }
  const copyCliBtn = document.getElementById("btn-copy-cli");
  if (copyCliBtn && cliCmd) {
    copyCliBtn.onclick = () => copyText(cliCmd, copyCliBtn);
  }
  const copyMdBtn = document.getElementById("btn-copy-md");
  if (copyMdBtn && p?.rawMarkdown) {
    copyMdBtn.onclick = () => copyText(p.rawMarkdown, copyMdBtn);
  }
  const btnRendered = document.getElementById("btn-doc-rendered");
  if (btnRendered) {
    btnRendered.onclick = () => {
      state.docMode = "rendered";
      renderInspector();
    };
  }
  const btnRaw = document.getElementById("btn-doc-raw");
  if (btnRaw) {
    btnRaw.onclick = () => {
      state.docMode = "raw";
      renderInspector();
    };
  }
  container.querySelectorAll("[data-url]").forEach((el) => {
    el.addEventListener("click", () => openExternalUrl(el.getAttribute("data-url")));
  });
}

function renderAll() {
  renderTopControls();
  renderLedger();
  renderInspector();
}

function bindShellEvents() {
  const input = document.getElementById("sd-search-input");
  if (input) {
    input.addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => runSearch(input.value), 260);
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        clearTimeout(searchTimer);
        runSearch(input.value);
      }
    });
  }

  window.addEventListener("keydown", (e) => {
    if (e.key === "/" && document.activeElement !== input) {
      e.preventDefault();
      input?.focus();
    }
  });

  document.getElementById("sd-search-clear")?.addEventListener("click", () => {
    if (input) input.value = "";
    runSearch("");
  });

  document.getElementById("tab-discover")?.addEventListener("click", () => {
    state.tab = "discover";
    state.mobileDetailOpen = false;
    ensureSelection();
    renderAll();
  });

  document.getElementById("tab-installed")?.addEventListener("click", () => {
    state.tab = "installed";
    state.mobileDetailOpen = false;
    ensureSelection();
    renderAll();
  });

  document.getElementById("btn-lang")?.addEventListener("click", () => {
    state.lang = state.lang === "zh" ? "en" : "zh";
    renderAll();
  });

  document.getElementById("btn-refresh")?.addEventListener("click", async () => {
    if (!state.connected) return;
    try {
      const data = await callBackend("app_get_state", {
        query: state.query,
        refreshLive: true,
      });
      applyServerState(data);
    } catch (err) {
      showToast(err.message || String(err), true);
    }
  });

  document.getElementById("sd-filter-bar")?.addEventListener("click", (e) => {
    const chip = e.target.closest("[data-q]");
    if (!chip) return;
    const q = chip.getAttribute("data-q") || "";
    if (input) input.value = q;
    runSearch(q);
  });

  document.getElementById("sd-ledger-list")?.addEventListener("click", (e) => {
    const row = e.target.closest("[data-skill]");
    if (!row) return;
    selectSkill(row.getAttribute("data-skill"), true);
  });

  document.getElementById("sd-ledger-list")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      const row = e.target.closest("[data-skill]");
      if (row) {
        e.preventDefault();
        selectSkill(row.getAttribute("data-skill"), true);
      }
    }
  });

  document.getElementById("btn-mobile-back")?.addEventListener("click", () => {
    state.mobileDetailOpen = false;
    renderLedger();
  });
}

function applyHostTheme(ctx) {
  if (!ctx) return;
  if (ctx.theme) {
    applyDocumentTheme(ctx.theme);
    document.documentElement.setAttribute("data-theme", ctx.theme);
  }
  if (ctx.styles?.variables) {
    applyHostStyleVariables(ctx.styles.variables);
  }
  if (ctx.styles?.css?.fonts && typeof applyHostFonts === "function") {
    applyHostFonts(ctx.styles.css.fonts);
  }
  if (typeof ctx.locale === "string" && !state._localeInitialized) {
    state._localeInitialized = true;
    state.lang = ctx.locale.toLowerCase().startsWith("zh") ? "zh" : "zh";
  }
}

async function boot() {
  bindShellEvents();
  renderAll();

  // Standalone browser preview fallback (outside MCP iframe)
  if (window.parent === window) {
    document.documentElement.setAttribute("data-theme", "dark");
    state.registrySkills = [
      { rank: 1, skillId: "find-skills", name: "find-skills", source: "vercel-labs/skills", installs: 1490000, installed: true },
      { rank: 2, skillId: "vercel-react-best-practices", name: "vercel-react-best-practices", source: "vercel-labs/agent-skills", installs: 1360000, installed: false },
      { rank: 3, skillId: "frontend-design", name: "frontend-design", source: "anthropics/skills", installs: 1237437, installed: true },
      { rank: 4, skillId: "web-design-guidelines", name: "web-design-guidelines", source: "vercel-labs/agent-skills", installs: 1085000, installed: false },
    ];
    state.installedSkills = [
      { skillId: "frontend-design", name: "frontend-design", source: "anthropics/skills", scope: "global", description: "Guidance for distinctive, intentional visual design when building new UI.", budget: { totalBytes: 9461, lineCount: 71, approxTokens: 2365, readPercent: 20.5, status: "optimal" } },
      { skillId: "find-skills", name: "find-skills", source: "vercel-labs/skills", scope: "global", description: "Helps users discover and install agent skills.", budget: { totalBytes: 5472, lineCount: 141, approxTokens: 1368, readPercent: 11.8, status: "optimal" } },
    ];
    state.selectedKey = "frontend-design";
    state.selectedItem = state.registrySkills[2];
    state.preview = {
      skillId: "frontend-design",
      name: "frontend-design",
      source: "anthropics/skills",
      description: "Guidance for distinctive, intentional visual design when building new UI or reshaping an existing one.",
      files: ["SKILL.md", "LICENSE.txt"],
      budget: { totalBytes: 9461, lineCount: 71, approxTokens: 2365, readPercent: 20.5, status: "optimal" },
      body: "# Frontend Design\n\nApproach this as the design lead at a design studio known for giving every client a distinct visual identity.\n\n- Ground choices in the product's subject matter\n- Avoid generic template chrome and overused clichés\n- Respect Antigravity host themes and reduced-motion settings",
      rawMarkdown: "---\nname: frontend-design\n---\n# Frontend Design\n...",
    };
    renderAll();
    return;
  }

  app = new App({ name: "SkillDeck", version: "0.1.0" }, {});

  app.ontoolinput = ({ arguments: args }) => {
    if (args?.query) {
      state.query = String(args.query);
      const input = document.getElementById("sd-search-input");
      if (input) input.value = state.query;
    }
    if (args?.tab === "installed" || args?.tab === "discover") {
      state.tab = args.tab;
    }
    renderAll();
  };

  app.ontoolresult = (result) => {
    if (result?.structuredContent) {
      applyServerState(result.structuredContent);
      // Hydrate live leaderboard in background if initial boot used instant seed
      if (result.structuredContent?.registry?.sourceMode === "seed-instant") {
        callBackend("app_get_state", { query: state.query, refreshLive: true })
          .then((fresh) => applyServerState(fresh))
          .catch(() => {});
      }
    }
  };

  app.onhostcontextchanged = (ctx) => {
    applyHostTheme(ctx);
  };

  await app.connect();
  state.connected = true;
  state.hostCaps = app.getHostCapabilities() || {};
  applyHostTheme(app.getHostContext());
  renderAll();

  // If opened from global entrypoint before ontoolresult or needing initial state
  if (!state.registrySkills.length && !state.installedSkills.length) {
    try {
      const initial = await callBackend("app_get_state", { query: state.query, refreshLive: true });
      applyServerState(initial);
    } catch (err) {
      showToast(err.message || String(err), true);
    }
  }
}

boot();
