# Antigravity SkillDeck

> **Google Antigravity 原生可视化 `skills.sh` 技能市场与本地管理工具（MCP App 插件）**  
> 免登录 · 零 API Key · 零第三方 Python 依赖 · 兼容 `npx skills` (`.skill-lock.json`)

[English Documentation](./README.en.md)

**Antigravity SkillDeck** 是一个专为 **Google Antigravity（桌面客户端 & IDE）** 打造的原生可视化插件（基于 SEP-1865 **MCP Apps** 标准构建）。它将 [skills.sh](https://www.skills.sh) 开放技能生态直接嵌入 Antigravity 的左侧全局栏、右侧辅助面板（Side Pane `+`）以及对话流中。

---

## 核心特性

- **免登录直连 `skills.sh` 榜单**：实时搜索社区热门技能、查看总安装量与代码仓库来源，无需注册账号或配置任何 Token / API Key。
- **在线阅读与审查 `SKILL.md`**：安装前即可在右侧阅读器中切换「排版阅读视图」与「原始 `SKILL.md` 源码」，并一键复制 `npx skills add` 命令或全文。
- **Antigravity 专属上下文体积预算仪（Context Budget Meter）**：自动解析 YAML Frontmatter，精准对比 Antigravity 的 **24 KB 预加载无截断线** 与 **45 KiB / 800 行单次读取上限**，估算 Token 占用。
- **多作用域一键安装 / 更新 / 卸载**：
  - `Global (~/.agents/skills)`：全局共享目录，自动维护 `~/.agents/.skill-lock.json`（与 `npx skills` CLI、Claude Code、Cursor 等工具完全互通）；
  - `Antigravity Global (~/.gemini/config/skills)`：Antigravity 专属全局技能目录；
  - `Workspace (<project>/.agents/skills)`：当前项目级技能目录，方便随 Git 共享给团队。
- **无 Node 环境也可独立工作**：后端采用 **纯 Python 3.8+ 标准库** 编写，优先通过本机 `git sparse-checkout` 完整拉取技能目录（保留 `references/`、`scripts/`、`LICENSE.txt` 等附属文件），无 Git 时自动回退 HTTPS Raw 下载。
- **原生主题自适应 & 中英双语**：自动跟随 Antigravity 亮色 / 暗色主题切换，支持面板内一键切换 `中文 / EN`。

---

## 快速安装

### 方式一：通过本地脚本一键安装（推荐 Windows / macOS / Linux）

只需本机装有 **Python 3.8+**（及可选的 `git`）：

```bash
git clone https://github.com/gyl-coding/antigravity-skilldeck.git
cd antigravity-skilldeck
python install.py
```

*(macOS / Linux 若无 `python` 别名可执行 `python3 install.py`)*

安装脚本会自动将插件部署至 `~/.gemini/config/plugins/skilldeck/`，无需重启 Antigravity 即可热加载生效。

### 方式二：通过 Antigravity CLI 安装

```bash
agy plugin install https://github.com/gyl-coding/antigravity-skilldeck
```

---

## 如何打开可视化面板

安装完成后，你可以通过以下任意一种方式打开 **SkillDeck**：

1. **左侧全局导航栏**：点击左侧边栏出现的 **SkillDeck** 入口，打开全屏双栏管理视图；
2. **右侧辅助面板（Side Pane）**：点击右上角辅助面板的 **`+`** 按钮，选择 **SkillDeck** 固定在侧边栏；
3. **对话指令触发**：直接在对话框对 Agent 说：
   - *“打开 SkillDeck 面板”*
   - *“打开 SkillDeck 搜索 react 相关的技能”*
   - *“用 SkillDeck 查看我本地已安装的技能”*

---

## 目录结构与二次开发

```text
antigravity-skilldeck/
├── plugin.json               # Antigravity 插件清单
├── mcp_config.json           # MCP Stdio 服务配置
├── install.py / uninstall.py # 跨平台安装与卸载脚本
├── assets/
│   └── logo.svg              # 插件矢量图标
├── server/
│   ├── main.py               # 零依赖 MCP Apps (SEP-1865) JSON-RPC 服务端
│   └── skills_service.py     # skills.sh 检索、预算计算、Git 稀疏检出安装器
├── skills/
│   └── skilldeck/SKILL.md    # 引导 Agent 自动唤起面板的配套技能
├── ui/
│   ├── template.html         # 前端 HTML 骨架
│   ├── styles.css            # 亮暗自适应样式表
│   └── app.js                # 前端交互逻辑（基于 @modelcontextprotocol/ext-apps）
├── vendor/
│   └── ext-apps.mjs          # 官方 @modelcontextprotocol/ext-apps 预打包单文件 SDK
├── scripts/
│   └── build_ui.py           # 纯 Python 单文件 HTML 打包脚本（无需 Node/Vite）
├── dist/
│   └── app.html              # 打包产物（text/html;profile=mcp-app）
└── tests/
    └── test_skilldeck.py     # 自动化单元测试套件
```

修改 `ui/` 下的前端代码后，直接运行以下命令即可重新打包单文件 UI（无需安装 Node.js）：

```bash
python scripts/build_ui.py
python install.py
```

运行测试：

```bash
python -m unittest discover -s tests -v
```

---

## 卸载

在 Antigravity 的 **Customizations > Plugins** 页面中关闭或卸载 **SkillDeck**，或直接运行：

```bash
python uninstall.py
```

---

## License

[MIT License](./LICENSE)
