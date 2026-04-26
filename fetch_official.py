#!/usr/bin/env python3
"""ClaudeBar — fetch the official Claude Code usage percentages.

Spawns Claude Code in a hidden pseudo-terminal, sends `/usage`, scrapes the
TUI panel for the two percentages and reset times. Prints JSON to stdout.

Cost: ~25–35 seconds wall time, **zero API tokens** (the /usage slash command
is purely client-side and does not invoke any model).
"""
import fcntl
import json
import os
import pty
import re
import select
import shutil
import struct
import sys
import termios
import time

TIMEOUT_TOTAL = 60
DEBUG = os.environ.get("FETCH_DEBUG") == "1"


def _dbg(msg):
    if DEBUG:
        sys.stderr.write(f"[fetch] {msg}\n")


def find_claude_bin():
    """Locate the claude executable, trying common install paths."""
    if path := shutil.which("claude"):
        return path
    for p in (
        "~/.local/bin/claude",
        "~/.claude/local/claude",
        "/opt/homebrew/bin/claude",
        "/usr/local/bin/claude",
    ):
        full = os.path.expanduser(p)
        if os.path.exists(full):
            return full
    return None


def find_cwd():
    """Pick a directory the user has likely already trusted in Claude.

    We use the user's home dir; if not yet trusted, the trust dialog will
    appear and we auto-confirm.
    """
    return os.path.expanduser("~")


def strip_ansi(s):
    s = re.sub(r"\x1b\][^\x07]*\x07", "", s)
    s = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", s)
    s = re.sub(r"\x1b[\(\)][AB012]", "", s)
    return s.replace("\r", "")


def fetch():
    claude_bin = find_claude_bin()
    if not claude_bin:
        return {"error": "claude executable not found in PATH or common locations"}

    cwd = find_cwd()
    os.chdir(cwd)

    pid, fd = pty.fork()
    if pid == 0:
        os.environ["TERM"] = "xterm-256color"
        os.execvp(claude_bin, [claude_bin])

    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 60, 200, 0, 0))

    buf = b""
    start = time.time()
    phase = "wait_trust"
    prompt_seen_at = None
    last_size = 0
    last_size_at = time.time()

    try:
        while time.time() - start < TIMEOUT_TOTAL:
            rlist, _, _ = select.select([fd], [], [], 0.4)
            if fd in rlist:
                try:
                    data = os.read(fd, 65536)
                    if data:
                        buf += data
                except OSError:
                    break

            compact = strip_ansi(buf.decode("utf-8", errors="replace")).replace(" ", "").replace("\n", "")

            if phase == "wait_trust":
                if "trustthisfolder" in compact:
                    _dbg("trust dialog detected, sending Enter")
                    time.sleep(0.7)
                    os.write(fd, b"\r")
                    phase = "wait_prompt"
                    time.sleep(1.5)
                elif "?forshortcuts" in compact:
                    _dbg("no trust dialog, prompt up")
                    phase = "wait_prompt"

            elif phase == "wait_prompt":
                if "?forshortcuts" in compact:
                    if prompt_seen_at is None:
                        prompt_seen_at = time.time()
                    elif time.time() - prompt_seen_at >= 1.5:
                        _dbg("sending /usage")
                        os.write(fd, b"/usage\r")
                        phase = "sent_usage"
                        last_size_at = time.time()

            elif phase == "sent_usage":
                if "%used" in compact and len(buf) != last_size:
                    last_size = len(buf)
                    last_size_at = time.time()
                if "%used" in compact and time.time() - last_size_at > 2.0:
                    _dbg("output stable, exiting")
                    break
    finally:
        try:
            os.kill(pid, 9)
        except Exception:
            pass
        try:
            os.waitpid(pid, os.WNOHANG)
        except Exception:
            pass

    return parse(strip_ansi(buf.decode("utf-8", errors="replace")))


def parse(text):
    """Parse percentages from the rendered /usage TUI panel.

    Expected (compacted) output contains:
        Currentsession  ████████████  68%used   Resets4:10pm
        Currentweek(allmodels)  ████████  49%used   Resets10am
    """
    compact = text.replace(" ", "")

    session_pct_m = re.search(r"Currentsession.{0,300}?(\d+(?:\.\d+)?)%used", compact, re.S)
    week_pct_m = re.search(r"Currentweek.{0,300}?(\d+(?:\.\d+)?)%used", compact, re.S)
    session_reset_m = re.search(r"Currentsession.{0,500}?Resets([0-9:]+(?:am|pm)?)", compact, re.S | re.I)
    week_reset_m = re.search(r"Currentweek.{0,500}?Resets([0-9:]+(?:am|pm)?)", compact, re.S | re.I)

    if not session_pct_m or not week_pct_m:
        return {"error": "could not parse percentages from /usage output", "raw_tail": text[-1500:]}

    return {
        "session_pct": float(session_pct_m.group(1)),
        "week_pct": float(week_pct_m.group(1)),
        "session_resets": session_reset_m.group(1) if session_reset_m else None,
        "week_resets": week_reset_m.group(1) if week_reset_m else None,
        "fetched_at": int(time.time()),
    }


if __name__ == "__main__":
    print(json.dumps(fetch(), indent=2, ensure_ascii=False))
