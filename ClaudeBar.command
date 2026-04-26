#!/bin/bash
# ClaudeBar launcher — double-click to start the menubar app
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
    case "${LANG:-en}" in
        zh*) MSG="请先在终端运行：bash install.sh" ;;
        *)   MSG="Please run install.sh first: bash install.sh" ;;
    esac
    osascript -e "display dialog \"$MSG\" buttons {\"OK\"} default button 1"
    exit 1
fi

# Run in background so closing this Terminal window doesn't kill the app
nohup ./.venv/bin/python3 monitor.py >/tmp/claudebar.log 2>&1 &
disown
echo "ClaudeBar started. Look at the menubar (top-right of screen)."
echo "Logs: /tmp/claudebar.log"
sleep 1
