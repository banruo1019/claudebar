# ClaudeBar

A macOS menubar app that shows your **Claude Code** usage in real time — with the **official** percentages, not estimates.

一个 macOS 状态栏小程序，实时显示你的 **Claude Code** 用量。直接读 `/usage` 命令的**官方百分比**，不是估算。

---

[English](#english) · [中文](#中文)

---

## English

### What it does

Pins three live progress bars to your menubar:

- **5h Window** — current 5-hour rate-limit window
- **This Week** — weekly rate limit
- **Trend** — projected end-of-window % at your current burn rate

Click the icon for details, manual refresh, plan switching, and language toggle.

### Why it's accurate

Most third-party Claude usage tools estimate from local token logs — they always drift from what Anthropic actually counts. ClaudeBar **runs Claude Code's own `/usage` command in a hidden pseudo-terminal** and scrapes the rendered TUI panel. The numbers match exactly what you see at `claude.ai → Settings → Usage`.

Cost: ~30 seconds wall time per fetch, **zero API tokens** (`/usage` is a purely client-side slash command).

A faster cost-based estimate (via [`ccusage`](https://github.com/ryoppippi/ccusage)) is shown as a fallback in the gap between official refreshes.

### Requirements

- macOS (tested on 15+, Apple Silicon)
- Python 3.9+
- Node.js (for `ccusage`)
- [Claude Code](https://docs.claude.com/en/docs/claude-code) authenticated to your Anthropic account

### Install

```bash
git clone https://github.com/banruo1019/claudebar.git
cd claudebar
bash install.sh
```

Then double-click `ClaudeBar.command` to launch.

### Auto-start at login

Click the menubar icon → check **Start at Login**. ClaudeBar registers a LaunchAgent at `~/Library/LaunchAgents/com.claudebar.monitor.plist`.

### Calibrating the cost-based estimate

The estimate fallback uses cost-per-USD limits per plan. Defaults are calibrated from community reports, but Anthropic doesn't publish exact limits and they vary. To dial it in:

1. In Claude Code, run `/usage` and note the two percentages
2. Click the menubar icon → **Calibrate via /usage…**
3. Enter the percentages — ClaudeBar back-solves the dollar limit and saves it

This only affects the estimate fallback; the official numbers are always exact.

### Supported plans

Pro ($20), Max 5x ($100), Max 20x ($200) — switch in the menu. Each plan has its own calibrated limits, persisted across launches.

### How it works

```
┌─────────────────────────────────────────────────────────┐
│ Menubar app (rumps)        every 60s    every 25 min    │
│  ├─ ccusage (estimate) ◄── refresh                      │
│  └─ /usage scraper (official) ◄────────── auto-fetch    │
└─────────────────────────────────────────────────────────┘
```

- `monitor.py` — the menubar UI (Python + [rumps](https://github.com/jaredks/rumps))
- `fetch_official.py` — pty-based `/usage` scraper
- `i18n.py` — bilingual string table (auto-detects from `$LANG`)
- `~/.claude-usage-monitor.json` — user config (plan, language, calibrated limits)
- `~/.claude-usage-monitor-official.json` — cached last official fetch

### Limitations

- macOS only (uses `pty` + `rumps`)
- The first `/usage` fetch may take longer if Claude Code shows a "trust this folder" dialog (auto-confirmed by the scraper)
- If Claude Code's TUI rendering changes significantly in a future release, the regex parser may need updating
- Numbers from `/usage` are described by Anthropic as "approximate, based on local sessions on this machine — does not include other devices or claude.ai" — use other devices? expect a slight underestimate

### License

MIT — see [LICENSE](LICENSE).

---

## 中文

### 这个工具能做什么

在 macOS 状态栏（屏幕右上角那条）固定显示三条进度条：

- **5 小时窗口** — 当前 5 小时限额窗口的使用比例
- **本周用量** — 每周限额的使用比例
- **趋势预测** — 按当前烧 token 的速度，5 小时窗口结束时会到多少%

点状态栏图标可以看详情、手动刷新、切换套餐、切换语言。

### 为什么数据是准的

大部分第三方 Claude 用量工具都是从本地 token 日志估算 —— 永远跟 Anthropic 实际计的数字对不上。ClaudeBar 的做法是**起一个隐藏的伪终端跑 Claude Code，发送 `/usage` 命令，然后扒它渲染出来的 TUI 面板**。数字和你在 `claude.ai → 设置 → Usage` 里看到的完全一致。

代价：每次抓取约 30 秒，**消耗 0 个 API token**（`/usage` 是纯本地命令，不调模型）。

为了在两次官方抓取之间填补空隙，ClaudeBar 还会用 [`ccusage`](https://github.com/ryoppippi/ccusage) 做基于成本的快速估算作为备用。

### 系统要求

- macOS（测过 15+，Apple Silicon）
- Python 3.9 或更高
- Node.js（`ccusage` 需要）
- [Claude Code](https://docs.claude.com/en/docs/claude-code) 已登录你的 Anthropic 账户

### 安装

```bash
git clone https://github.com/banruo1019/claudebar.git
cd claudebar
bash install.sh
```

然后双击 `ClaudeBar.command` 启动。

### 开机自启

点状态栏图标 → 勾选 **开机自动启动**。ClaudeBar 会在 `~/Library/LaunchAgents/com.claudebar.monitor.plist` 注册一个 LaunchAgent。

### 校准估算限额

备用的估算用的是按美元计的套餐限额。默认值是按社区数据校准的，但 Anthropic 没公开精确数字而且会变。要校准：

1. 在 Claude Code 里跑 `/usage`，记下两个百分比
2. 点状态栏图标 → **按 /usage 校准…**
3. 把百分比填进去 — ClaudeBar 反推美元限额并保存

只影响备用的估算值；官方数字永远是精确的。

### 支持的套餐

Pro ($20)、Max 5x ($100)、Max 20x ($200) — 在菜单里切换。每个套餐有独立的校准限额，重启不丢。

### 工作原理

```
┌─────────────────────────────────────────────────────────┐
│ 状态栏程序 (rumps)         每 60 秒       每 25 分钟        │
│  ├─ ccusage（估算）   ◄── 刷新一次                          │
│  └─ /usage 抓取（官方）◄──────────────── 自动抓一次          │
└─────────────────────────────────────────────────────────┘
```

- `monitor.py` — 状态栏 UI（Python + [rumps](https://github.com/jaredks/rumps)）
- `fetch_official.py` — 基于 pty 的 `/usage` 抓取脚本
- `i18n.py` — 双语字符串表（按 `$LANG` 自动检测）
- `~/.claude-usage-monitor.json` — 用户配置（套餐、语言、校准限额）
- `~/.claude-usage-monitor-official.json` — 上次官方抓取的缓存

### 局限

- 仅 macOS（用了 `pty` 和 `rumps`）
- 第一次抓 `/usage` 可能需要稍长时间，因为 Claude Code 会弹"信任此文件夹"对话框（脚本会自动确认）
- 如果未来 Claude Code TUI 渲染大改，正则解析可能需要更新
- Anthropic 在 `/usage` 面板里写的是"基于本机本地会话的近似值，不包含其他设备或 claude.ai 的用量" —— 如果你在多台设备上用，数字会偏低

### 许可证

MIT — 见 [LICENSE](LICENSE)。
