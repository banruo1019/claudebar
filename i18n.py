"""ClaudeBar 双语字符串表 / Bilingual strings for ClaudeBar."""
import json
import locale
import os
from pathlib import Path

CONFIG_PATH = Path.home() / ".claude-usage-monitor.json"

# (zh, en) 元组 — 顺序固定，第一项中文，第二项英文
STRINGS = {
    # 状态栏
    "title_loading":       ("Claude …",                            "Claude …"),
    "title_error":         ("Claude ⚠️",                            "Claude ⚠️"),
    "tag_official":        ("官",                                   "✓"),
    "tag_estimate":        ("估",                                   "~"),
    "label_5h_short":      ("5h",                                   "5h"),
    "label_week_short":    ("周",                                   "wk"),

    # 下拉菜单条目
    "menu_5h":             ("5小时窗口",                             "5h Window"),
    "menu_week":           ("本周用量",                              "This Week"),
    "menu_trend":          ("趋势预测",                              "Trend"),
    "menu_detail":         ("详情",                                  "Detail"),
    "menu_source":         ("数据来源",                              "Data Source"),
    "menu_loading":        ("加载中…",                               "Loading…"),
    "menu_dash":           ("—",                                    "—"),

    # 操作按钮
    "btn_fetch_official":      ("立即抓取官方数据（约 30 秒）",         "Fetch Official Now (~30s)"),
    "btn_fetch_official_busy": ("抓取中…（约 30 秒）",                 "Fetching…(~30s)"),
    "btn_refresh":             ("立即刷新",                            "Refresh Now"),
    "btn_calibrate":           ("按 /usage 校准…",                     "Calibrate via /usage…"),
    "btn_plan":                ("我的套餐：{plan}",                    "My Plan: {plan}"),
    "btn_autostart":           ("开机自动启动",                        "Start at Login"),
    "btn_open_config":         ("打开配置文件",                        "Open Config File"),
    "btn_language":            ("界面语言：{lang}",                    "Language: {lang}"),
    "lang_zh":                 ("中文",                              "中文"),
    "lang_en":                 ("English",                          "English"),
    "btn_quit":                ("退出",                              "Quit"),

    # 详情文案
    "detail_active":           ("当前活跃会话",                        "Active session"),
    "detail_active_remain":    ("当前活跃会话，剩 {min} 分钟",         "Active session, {min} min left"),
    "detail_idle":             ("当前没有活跃会话",                    "No active session"),
    "trend_suffix":            ("按当前速度 5h 结束时（估算）",        "projected end of 5h (estimate)"),

    # 数据来源描述
    "src_official":            ("官方 /usage 数据 · {age} 分钟前抓的 · 重置 {sr} / 周一 {wr}",
                                "Official /usage · {age} min ago · resets {sr} / Mon {wr}"),
    "src_est_fetching":        ("估算（按 cost 折算限额）· 正在抓官方数据…",
                                "Estimate (cost-based) · fetching official data…"),
    "src_est_stale":           ("估算（按 cost 折算限额）· 上次官方数据 {age} 分钟前已过期",
                                "Estimate (cost-based) · last official data {age} min ago, stale"),
    "src_est_never":           ("估算（按 cost 折算限额）· 还没抓过官方数据",
                                "Estimate (cost-based) · official data not yet fetched"),
    "src_ccusage_err":         ("ccusage 报错",                                                 "ccusage error"),
    "row_5h_official":         ("5小时窗口  {bar}  {pct}   重置 {reset}",                       "5h Window    {bar}  {pct}   resets {reset}"),
    "row_week_official":       ("本周用量    {bar}  {pct}   重置 周一 {reset}",                  "This Week    {bar}  {pct}   resets Mon {reset}"),
    "row_5h_est":              ("5小时窗口  {bar}  {pct}   ${used:.2f} / ${limit:.0f}",         "5h Window    {bar}  {pct}   ${used:.2f} / ${limit:.0f}"),
    "row_week_est":            ("本周用量    {bar}  {pct}   ${used:.2f} / ${limit:.0f}",         "This Week    {bar}  {pct}   ${used:.2f} / ${limit:.0f}"),
    "row_trend":               ("趋势预测    {bar}  {pct}   {suffix}",                          "Trend         {bar}  {pct}   {suffix}"),
    "row_5h_loading":          ("5小时窗口  加载中…",                                            "5h Window    Loading…"),
    "row_week_loading":        ("本周用量    加载中…",                                          "This Week    Loading…"),
    "row_trend_loading":       ("趋势预测    加载中…",                                          "Trend         Loading…"),

    # 错误
    "err_prefix":              ("出错：{msg}",                                                 "Error: {msg}"),
    "err_install_node":        ("请确认 Node.js 已安装",                                        "Please install Node.js"),
    "err_ccusage_timeout":     ("ccusage 超时（45s）",                                          "ccusage timed out (45s)"),
    "err_ccusage_no_npx":      ("找不到 npx，请先装 Node.js",                                   "npx not found, install Node.js first"),
    "err_ccusage_parse":       ("解析失败: {msg}",                                              "Parse error: {msg}"),
    "err_ccusage_unknown":     ("未知错误: {msg}",                                              "Unknown error: {msg}"),

    # 校准对话框
    "cal_title":               ("按 /usage 校准",                                              "Calibrate via /usage"),
    "cal_message":             ("在 Claude Code 里输入 /usage（或在 claude.ai → 设置 → Usage 看），\n"
                                "把它显示的两个百分比填到下面（只要数字，不要 %）。\n"
                                "当前已用：5h ${cost5h:.2f}  ·  周 ${costwk:.2f}",
                                "Run /usage in Claude Code (or visit claude.ai → Settings → Usage),\n"
                                "then enter both percentages below (numbers only, no %).\n"
                                "Current: 5h ${cost5h:.2f}  ·  week ${costwk:.2f}"),
    "cal_default_text":        ("5h=67, week=42",                                              "5h=67, week=42"),
    "cal_ok":                  ("校准",                                                       "Calibrate"),
    "cal_cancel":              ("取消",                                                       "Cancel"),
    "cal_fail_no_data":        ("读不到 ccusage 数据：{msg}",                                  "Cannot read ccusage data: {msg}"),
    "cal_fail_no_5h_data":     ("当前 5 小时窗口没有用量记录，先用一会 Claude Code 再来校准",   "No usage in current 5h window — use Claude Code a bit, then calibrate"),
    "cal_fail_no_week_data":   ("本周用量为 0，无法校准周限额",                                 "Weekly usage is 0, cannot calibrate"),
    "cal_fail_format":         ("请按 “5h=67, week=42” 这种格式输入",                          "Please enter as “5h=67, week=42”"),
    "cal_fail_zero":           ("百分比必须大于 0（在 Claude Code 里跑两轮再来）",              "Percentages must be > 0 (run a couple turns in Claude Code first)"),
    "cal_done_title":          ("{plan} 已校准",                                              "{plan} calibrated"),
    "cal_done_body":           ("5h ${l5}  ·  周 ${lw}",                                       "5h ${l5}  ·  week ${lw}"),

    # 通知
    "notify_app":              ("Claude 用量监测",                                             "ClaudeBar"),
    "notify_autostart":        ("开机自启",                                                   "Start at Login"),
    "notify_autostart_on":     ("已开启，下次开机自动运行",                                    "Enabled, will start on next login"),
    "notify_autostart_off":    ("已关闭",                                                     "Disabled"),
}


def detect_locale():
    """If user already saved a preference, use it. Otherwise auto-detect from system."""
    try:
        if CONFIG_PATH.exists():
            cfg = json.loads(CONFIG_PATH.read_text())
            if cfg.get("language") in ("zh", "en"):
                return cfg["language"]
    except Exception:
        pass

    for env in ("LANG", "LC_ALL", "LC_MESSAGES"):
        v = os.environ.get(env, "")
        if v.lower().startswith("zh"):
            return "zh"
        if v.lower().startswith("en"):
            return "en"
    try:
        loc = locale.getdefaultlocale()[0] or ""
        if loc.lower().startswith("zh"):
            return "zh"
    except Exception:
        pass
    return "en"


_current_lang = detect_locale()


def set_lang(lang):
    global _current_lang
    if lang in ("zh", "en"):
        _current_lang = lang


def get_lang():
    return _current_lang


def t(key, **kwargs):
    pair = STRINGS.get(key)
    if not pair:
        return key
    text = pair[0] if _current_lang == "zh" else pair[1]
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text
