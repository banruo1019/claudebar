#!/usr/bin/env python3
"""ClaudeBar — macOS menubar app that shows your Claude Code usage in real time.

Reads two data sources:
  · Claude Code's own /usage TUI panel (via fetch_official.py) — exact, official %
  · ccusage's local JSONL aggregation (via npx ccusage) — fast estimate fallback
"""

import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import rumps

import i18n
from i18n import t, get_lang, set_lang

CONFIG_PATH = Path.home() / ".claude-usage-monitor.json"
OFFICIAL_CACHE_PATH = Path.home() / ".claude-usage-monitor-official.json"
FETCH_OFFICIAL_SCRIPT = Path(__file__).resolve().parent / "fetch_official.py"
OFFICIAL_FRESH_SECONDS = 30 * 60
OFFICIAL_AUTO_INTERVAL = 25 * 60

# Default cost-based limits (USD) per plan, calibrated against community reports.
# Override via "Calibrate via /usage…" menu — those values get saved per-plan.
DEFAULT_CONFIG = {
    "plan": "max5",
    "language": None,  # null = auto-detect on first launch
    "refresh_seconds": 60,
    "limits": {
        "pro":   {"5h":    7.0, "week":  340.0},
        "max5":  {"5h":   36.0, "week": 1700.0},
        "max20": {"5h":  144.0, "week": 6800.0},
    },
}

PLAN_LABEL = {"pro": "Pro ($20)", "max5": "Max 5x ($100)", "max20": "Max 20x ($200)"}

LAUNCH_AGENT_LABEL = "com.claudebar.monitor"
LAUNCH_AGENT_PATH = Path.home() / "Library" / "LaunchAgents" / f"{LAUNCH_AGENT_LABEL}.plist"
APP_DIR = Path(__file__).resolve().parent
PYTHON_BIN = APP_DIR / ".venv" / "bin" / "python3"


# ----------------------- Config -----------------------

def load_config():
    if CONFIG_PATH.exists():
        try:
            on_disk = json.loads(CONFIG_PATH.read_text())
            on_disk_limits = on_disk.get("limits", {})
            looks_like_old_format = any(
                v.get("5h", 0) > 10000 or v.get("week", 0) > 10000
                for v in on_disk_limits.values() if isinstance(v, dict)
            )
            if looks_like_old_format:
                on_disk_limits = {}
            merged = {**DEFAULT_CONFIG, **on_disk}
            merged["limits"] = {**DEFAULT_CONFIG["limits"], **on_disk_limits}
            return merged
        except Exception:
            pass
    return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(cfg):
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))


# ----------------------- Helpers -----------------------

def progress_bar(pct, width=6):
    pct = max(0.0, min(100.0, pct))
    filled = round(width * pct / 100)
    return "█" * filled + "░" * (width - filled)


def format_pct(pct):
    if pct >= 100:
        return "100%↑"
    return f"{pct:.0f}%"


# ----------------------- ccusage estimate -----------------------

def fetch_ccusage():
    try:
        proc = subprocess.run(
            ["npx", "-y", "ccusage@latest", "blocks", "--json"],
            capture_output=True, text=True, timeout=45,
            env={**os.environ, "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"},
        )
        if proc.returncode != 0:
            return None, (proc.stderr or proc.stdout or "ccusage exit non-zero").strip()[:200]
        return json.loads(proc.stdout), None
    except subprocess.TimeoutExpired:
        return None, t("err_ccusage_timeout")
    except FileNotFoundError:
        return None, t("err_ccusage_no_npx")
    except json.JSONDecodeError as exc:
        return None, t("err_ccusage_parse", msg=str(exc))
    except Exception as exc:  # noqa: BLE001
        return None, t("err_ccusage_unknown", msg=str(exc))


def compute_metrics(data, limits):
    blocks = data.get("blocks", [])

    active = next((b for b in blocks if b.get("isActive")), None)
    active_cost = (active or {}).get("costUSD", 0) or 0

    projection = (active or {}).get("projection") or {}
    projected_cost = projection.get("totalCost", active_cost) or active_cost

    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    weekly_cost = 0.0
    for b in blocks:
        if b.get("isGap"):
            continue
        try:
            start = datetime.fromisoformat(b["startTime"].replace("Z", "+00:00"))
        except Exception:
            continue
        if start >= week_ago:
            weekly_cost += b.get("costUSD", 0) or 0

    five_h_pct = (active_cost / limits["5h"]) * 100 if limits["5h"] else 0
    week_pct = (weekly_cost / limits["week"]) * 100 if limits["week"] else 0
    speed_pct = (projected_cost / limits["5h"]) * 100 if limits["5h"] else 0

    return {
        "five_h_cost": active_cost,
        "five_h_pct": five_h_pct,
        "week_cost": weekly_cost,
        "week_pct": week_pct,
        "projected_cost": projected_cost,
        "speed_pct": speed_pct,
        "active": active is not None,
        "remaining_min": projection.get("remainingMinutes"),
    }


# ----------------------- Official (TUI scrape) -----------------------

def load_official_cache():
    if OFFICIAL_CACHE_PATH.exists():
        try:
            return json.loads(OFFICIAL_CACHE_PATH.read_text())
        except Exception:
            pass
    return None


def save_official_cache(data):
    try:
        OFFICIAL_CACHE_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    except Exception:
        pass


def fetch_official_blocking():
    try:
        proc = subprocess.run(
            [sys.executable, str(FETCH_OFFICIAL_SCRIPT)],
            capture_output=True, text=True, timeout=70,
            env={**os.environ, "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"},
        )
        if proc.returncode != 0:
            return {"error": f"exit {proc.returncode}: {proc.stderr[:200]}"}
        return json.loads(proc.stdout)
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}


# ----------------------- Autostart (LaunchAgent) -----------------------

def autostart_plist_content():
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{LAUNCH_AGENT_LABEL}</string>
    <key>ProgramArguments</key>
    <array>
        <string>{PYTHON_BIN}</string>
        <string>{APP_DIR / 'monitor.py'}</string>
    </array>
    <key>WorkingDirectory</key>
    <string>{APP_DIR}</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <false/>
    <key>StandardOutPath</key>
    <string>/tmp/claudebar.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/claudebar.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
    </dict>
</dict>
</plist>
"""


def autostart_enabled():
    return LAUNCH_AGENT_PATH.exists()


def autostart_enable():
    LAUNCH_AGENT_PATH.parent.mkdir(parents=True, exist_ok=True)
    LAUNCH_AGENT_PATH.write_text(autostart_plist_content())
    subprocess.run(["launchctl", "unload", str(LAUNCH_AGENT_PATH)], capture_output=True)
    subprocess.run(["launchctl", "load", str(LAUNCH_AGENT_PATH)], capture_output=True)


def autostart_disable():
    if LAUNCH_AGENT_PATH.exists():
        subprocess.run(["launchctl", "unload", str(LAUNCH_AGENT_PATH)], capture_output=True)
        LAUNCH_AGENT_PATH.unlink()


# ----------------------- App -----------------------

class ClaudeBar(rumps.App):
    def __init__(self):
        super().__init__(t("title_loading"), quit_button=None)
        self.cfg = load_config()
        if self.cfg.get("language") in ("zh", "en"):
            set_lang(self.cfg["language"])
        else:
            self.cfg["language"] = get_lang()
            save_config(self.cfg)

        self.official = load_official_cache()
        self.official_in_flight = False
        self._fetch_lock = threading.Lock()

        self.item_5h = rumps.MenuItem(t("row_5h_loading"))
        self.item_week = rumps.MenuItem(t("row_week_loading"))
        self.item_trend = rumps.MenuItem(t("row_trend_loading"))
        self.item_detail = rumps.MenuItem(f"{t('menu_detail')}  {t('menu_dash')}")
        self.item_source = rumps.MenuItem(f"{t('menu_source')}  {t('menu_dash')}")

        self.plan_items = {
            key: rumps.MenuItem(PLAN_LABEL[key], callback=self._make_plan_setter(key))
            for key in PLAN_LABEL
        }
        self.plan_submenu = rumps.MenuItem(t("btn_plan", plan=PLAN_LABEL[self.cfg['plan']]))

        self.lang_items = {
            "zh": rumps.MenuItem(t("lang_zh"), callback=self._make_lang_setter("zh")),
            "en": rumps.MenuItem(t("lang_en"), callback=self._make_lang_setter("en")),
        }
        cur_lang_label = t("lang_zh") if get_lang() == "zh" else t("lang_en")
        self.lang_submenu = rumps.MenuItem(t("btn_language", lang=cur_lang_label))

        self.autostart_item = rumps.MenuItem(t("btn_autostart"), callback=self.toggle_autostart)
        self.autostart_item.state = 1 if autostart_enabled() else 0

        self.fetch_official_item = rumps.MenuItem(t("btn_fetch_official"), callback=self.manual_fetch_official)

        self.menu = [
            self.item_5h,
            self.item_week,
            self.item_trend,
            None,
            self.item_detail,
            self.item_source,
            None,
            self.fetch_official_item,
            rumps.MenuItem(t("btn_refresh"), callback=self.manual_refresh),
            rumps.MenuItem(t("btn_calibrate"), callback=self.calibrate),
            (self.plan_submenu, list(self.plan_items.values())),
            (self.lang_submenu, list(self.lang_items.values())),
            self.autostart_item,
            rumps.MenuItem(t("btn_open_config"), callback=self.open_config),
            None,
            rumps.MenuItem(t("btn_quit"), callback=rumps.quit_application),
        ]
        self._mark_plan_selection()
        self._mark_lang_selection()

        self.timer = rumps.Timer(self.refresh, self.cfg.get("refresh_seconds", 60))
        self.timer.start()
        self.official_timer = rumps.Timer(self._auto_fetch_tick, OFFICIAL_AUTO_INTERVAL)
        self.official_timer.start()
        threading.Timer(5.0, self._fetch_official_async).start()
        self.refresh(None)

    # ------- selection state helpers -------

    def _make_plan_setter(self, plan_key):
        def setter(_):
            self.cfg["plan"] = plan_key
            save_config(self.cfg)
            self.plan_submenu.title = t("btn_plan", plan=PLAN_LABEL[plan_key])
            self._mark_plan_selection()
            self.refresh(None)
        return setter

    def _mark_plan_selection(self):
        current = self.cfg["plan"]
        for key, item in self.plan_items.items():
            item.state = 1 if key == current else 0

    def _make_lang_setter(self, lang):
        def setter(_):
            set_lang(lang)
            self.cfg["language"] = lang
            save_config(self.cfg)
            self._relabel_all()
        return setter

    def _mark_lang_selection(self):
        current = get_lang()
        for key, item in self.lang_items.items():
            item.state = 1 if key == current else 0

    def _relabel_all(self):
        # Relabel all menu items with new language
        self.fetch_official_item.title = (
            t("btn_fetch_official_busy") if self.official_in_flight else t("btn_fetch_official"))
        self.plan_submenu.title = t("btn_plan", plan=PLAN_LABEL[self.cfg['plan']])
        self.lang_items["zh"].title = t("lang_zh")
        self.lang_items["en"].title = t("lang_en")
        cur_lang_label = t("lang_zh") if get_lang() == "zh" else t("lang_en")
        self.lang_submenu.title = t("btn_language", lang=cur_lang_label)
        self.autostart_item.title = t("btn_autostart")
        self._mark_lang_selection()
        # The other dynamic items (5h/week/trend/detail/source) will be relabeled by refresh()
        self.refresh(None)

    # ------- async official fetch -------

    def _auto_fetch_tick(self, _):
        self._fetch_official_async()

    def _fetch_official_async(self):
        with self._fetch_lock:
            if self.official_in_flight:
                return
            self.official_in_flight = True
            self.fetch_official_item.title = t("btn_fetch_official_busy")

        def worker():
            result = fetch_official_blocking()
            if result and "error" not in result:
                self.official = result
                save_official_cache(result)
            with self._fetch_lock:
                self.official_in_flight = False
                self.fetch_official_item.title = t("btn_fetch_official")
            self.refresh(None)

        threading.Thread(target=worker, daemon=True).start()

    def manual_fetch_official(self, _):
        self._fetch_official_async()

    # ------- menu actions -------

    def manual_refresh(self, _):
        self.refresh(None)

    def calibrate(self, _):
        data, err = fetch_ccusage()
        if err:
            rumps.alert(t("cal_title"), t("cal_fail_no_data", msg=err))
            return

        plan = self.cfg["plan"]
        limits = self.cfg["limits"][plan]
        m = compute_metrics(data, limits)

        if not m["active"] or m["five_h_cost"] <= 0:
            rumps.alert(t("cal_title"), t("cal_fail_no_5h_data"))
            return
        if m["week_cost"] <= 0:
            rumps.alert(t("cal_title"), t("cal_fail_no_week_data"))
            return

        win = rumps.Window(
            title=t("cal_title"),
            message=t("cal_message", cost5h=m["five_h_cost"], costwk=m["week_cost"]),
            default_text=t("cal_default_text"),
            ok=t("cal_ok"),
            cancel=t("cal_cancel"),
            dimensions=(320, 60),
        )
        response = win.run()
        if not response.clicked:
            return

        text_in = response.text.lower()
        m5h = re.search(r"5h\s*[:=]?\s*(\d+(?:\.\d+)?)", text_in)
        mwk = re.search(r"week\s*[:=]?\s*(\d+(?:\.\d+)?)", text_in)
        if not m5h or not mwk:
            rumps.alert(t("cal_title"), t("cal_fail_format"))
            return

        pct_5h = float(m5h.group(1)) / 100.0
        pct_wk = float(mwk.group(1)) / 100.0
        if pct_5h <= 0 or pct_wk <= 0:
            rumps.alert(t("cal_title"), t("cal_fail_zero"))
            return

        new_5h = round(m["five_h_cost"] / pct_5h, 2)
        new_wk = round(m["week_cost"] / pct_wk, 2)
        self.cfg["limits"][plan]["5h"] = new_5h
        self.cfg["limits"][plan]["week"] = new_wk
        save_config(self.cfg)
        rumps.notification(
            t("notify_app"),
            t("cal_done_title", plan=PLAN_LABEL[plan]),
            t("cal_done_body", l5=new_5h, lw=new_wk),
        )
        self.refresh(None)

    def open_config(self, _):
        if not CONFIG_PATH.exists():
            save_config(self.cfg)
        subprocess.Popen(["open", "-t", str(CONFIG_PATH)])

    def toggle_autostart(self, sender):
        if autostart_enabled():
            autostart_disable()
            sender.state = 0
            rumps.notification(t("notify_app"), t("notify_autostart"), t("notify_autostart_off"))
        else:
            autostart_enable()
            sender.state = 1
            rumps.notification(t("notify_app"), t("notify_autostart"), t("notify_autostart_on"))

    # ------- main refresh -------

    def _official_is_fresh(self):
        if not self.official or "fetched_at" not in self.official:
            return False
        return (int(time.time()) - self.official["fetched_at"]) < OFFICIAL_FRESH_SECONDS

    def refresh(self, _):
        ccusage_data, ccusage_err = fetch_ccusage()
        plan = self.cfg["plan"]
        limits = self.cfg["limits"][plan]
        m = compute_metrics(ccusage_data, limits) if not ccusage_err else None

        use_official = self._official_is_fresh()
        if use_official:
            five_h_pct = self.official["session_pct"]
            week_pct = self.official["week_pct"]
            sr = self.official.get("session_resets") or "?"
            wr = self.official.get("week_resets") or "?"
            age_min = (int(time.time()) - self.official["fetched_at"]) // 60
            tag = t("tag_official")
            source_detail = t("src_official", age=age_min, sr=sr, wr=wr)
        elif m is not None:
            five_h_pct = m["five_h_pct"]
            week_pct = m["week_pct"]
            tag = t("tag_estimate")
            if self.official_in_flight:
                source_detail = t("src_est_fetching")
            elif self.official:
                age_min = (int(time.time()) - self.official.get("fetched_at", 0)) // 60
                source_detail = t("src_est_stale", age=age_min)
            else:
                source_detail = t("src_est_never")
        else:
            self.title = t("title_error")
            self.item_5h.title = t("err_prefix", msg=ccusage_err[:60])
            self.item_week.title = t("menu_dash")
            self.item_trend.title = t("menu_dash")
            self.item_detail.title = t("err_install_node")
            self.item_source.title = f"{t('menu_source')}  {t('src_ccusage_err')}"
            return

        max_pct = max(five_h_pct, week_pct)
        if max_pct >= 90:
            indicator = "🔴"
        elif max_pct >= 70:
            indicator = "🟡"
        else:
            indicator = "🟢"

        self.title = (
            f"{indicator} {t('label_5h_short')} {progress_bar(five_h_pct)} {format_pct(five_h_pct)}{tag}"
            f"  {t('label_week_short')} {progress_bar(week_pct)} {format_pct(week_pct)}{tag}"
        )

        if use_official:
            self.item_5h.title = t("row_5h_official",
                bar=progress_bar(five_h_pct, 12), pct=format_pct(five_h_pct),
                reset=self.official.get("session_resets", "?"))
            self.item_week.title = t("row_week_official",
                bar=progress_bar(week_pct, 12), pct=format_pct(week_pct),
                reset=self.official.get("week_resets", "?"))
        else:
            self.item_5h.title = t("row_5h_est",
                bar=progress_bar(five_h_pct, 12), pct=format_pct(five_h_pct),
                used=m["five_h_cost"], limit=limits["5h"])
            self.item_week.title = t("row_week_est",
                bar=progress_bar(week_pct, 12), pct=format_pct(week_pct),
                used=m["week_cost"], limit=limits["week"])

        if m is not None:
            self.item_trend.title = t("row_trend",
                bar=progress_bar(m["speed_pct"], 12), pct=format_pct(m["speed_pct"]),
                suffix=t("trend_suffix"))
            if m["active"]:
                rem = m["remaining_min"]
                if rem:
                    self.item_detail.title = t("detail_active_remain", min=rem)
                else:
                    self.item_detail.title = t("detail_active")
            else:
                self.item_detail.title = t("detail_idle")
        else:
            self.item_trend.title = t("row_trend_loading")
            self.item_detail.title = t("menu_dash")

        self.item_source.title = f"{t('menu_source')}  {source_detail}"


if __name__ == "__main__":
    ClaudeBar().run()
