#!/bin/bash
# ClaudeBar — one-time installer / 一次性安装脚本
set -e
cd "$(dirname "$0")"

# Detect user language for messages
case "${LANG:-en}" in
    zh*)  ZH=1 ;;
    *)    ZH=0 ;;
esac

say() {
    if [ "$ZH" = "1" ]; then echo "$1"; else echo "$2"; fi
}

say "==> 检查 Python 3"  "==> Checking Python 3"
if ! command -v python3 >/dev/null 2>&1; then
    say "❌ 缺少 Python 3。请先安装：https://www.python.org/downloads/" \
        "❌ Python 3 not found. Install it first: https://www.python.org/downloads/"
    exit 1
fi

say "==> 检查 Node.js（ccusage 需要）" "==> Checking Node.js (required by ccusage)"
if ! command -v npx >/dev/null 2>&1; then
    say "❌ 缺少 Node.js。请先安装：https://nodejs.org/" \
        "❌ Node.js not found. Install it first: https://nodejs.org/"
    exit 1
fi

say "==> 检查 Claude Code" "==> Checking Claude Code"
if ! command -v claude >/dev/null 2>&1 && \
   [ ! -x "$HOME/.local/bin/claude" ] && \
   [ ! -x "$HOME/.claude/local/claude" ]; then
    say "❌ 没找到 claude 命令。请先安装 Claude Code：https://docs.claude.com/en/docs/claude-code" \
        "❌ claude not found. Install Claude Code first: https://docs.claude.com/en/docs/claude-code"
    exit 1
fi

say "==> 创建 Python 虚拟环境（.venv）" "==> Creating Python venv (.venv)"
python3 -m venv .venv

say "==> 安装 rumps（状态栏框架）" "==> Installing rumps (menubar framework)"
./.venv/bin/pip install --quiet --upgrade pip
./.venv/bin/pip install --quiet rumps

say "==> 预热 ccusage（首次会下载约 5MB）" "==> Warming up ccusage (~5MB first time)"
npx -y ccusage@latest --version >/dev/null

echo ""
say "✅ 安装完成。" "✅ Installation complete."
echo ""
say "现在双击「ClaudeBar.command」启动状态栏程序。" \
    "Now double-click \"ClaudeBar.command\" to launch the menubar app."
say "退出方法：点状态栏图标 → 退出。" \
    "To quit: click the menubar icon → Quit."
