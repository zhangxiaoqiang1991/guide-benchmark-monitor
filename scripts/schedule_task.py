#!/usr/bin/env python3
"""定时任务安装 / 卸载 / 一次性触发验证（macOS launchd）。

正式任务：按配置里的时间（默认每周五 10:00）跑 one_click.py 一键流程。
注意：本脚本只管理本 Skill 自己的临时/正式任务，不触碰用户已有的云端定时任务。

用法：
  python3 scripts/schedule_task.py --install          # 安装定时 LaunchAgent
  python3 scripts/schedule_task.py --uninstall       # 卸载本 Skill 的 LaunchAgent
  python3 scripts/schedule_task.py --validate-once   # 建一个 1 分钟后触发的一次性任务，等待执行后校验日志并清理
"""
import argparse
import datetime
import os
import plistlib
import subprocess
import sys
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = Path(HERE).parent
sys.path.insert(0, HERE)
from _common import load_config

# 配置在 main 解析参数后加载；这里只放默认占位，避免导入期读不到 --config。
CFG = {}
SCHED = {}
LABEL = "com.guide-benchmark-monitor.weekly"
WEEKDAY = 4
HOUR = 10
MINUTE = 0

AGENTS_DIR = Path.home() / "Library" / "LaunchAgents"
PLIST = AGENTS_DIR / f"{LABEL}.plist"
LOG = ROOT / "logs" / "one_click.log"


def _load_config(config_path: str = "") -> None:
    """把配置中的定时口径回填到模块级全局，供各子命令复用。"""
    global CFG, SCHED, LABEL, WEEKDAY, HOUR, MINUTE
    CFG = load_config(config_path)
    SCHED = CFG.get("schedule", {})
    LABEL = SCHED.get("label", "com.guide-benchmark-monitor.weekly")
    WEEKDAY = int(SCHED.get("weekday", 4))
    HOUR = int(SCHED.get("hour", 10))
    MINUTE = int(SCHED.get("minute", 0))

# launchd Weekday：周一=1 … 周日=7；配置用 Python 口径周一=0 … 周日=6，做一次换算。
def _launchd_weekday() -> int:
    return WEEKDAY + 1 if WEEKDAY != 6 else 7


def _sync_args() -> list[str]:
    return [sys.executable, str(ROOT / "scripts" / "one_click.py")]


def _write_plist(path: Path, start_interval: int | None = None, start_calendar: dict | None = None,
                  extra_args: list[str] | None = None):
    plist = {
        "Label": LABEL,
        "ProgramArguments": _sync_args() + (extra_args or []),
        "WorkingDirectory": str(ROOT),
        "StandardOutPath": str(LOG),
        "StandardErrorPath": str(LOG),
        "RunAtLoad": False,
    }
    if start_interval is not None:
        plist["StartInterval"] = start_interval
    if start_calendar is not None:
        plist["StartCalendarInterval"] = start_calendar
    path.write_bytes(plistlib.dumps(plist))


def install() -> int:
    AGENTS_DIR.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    cal = {"Weekday": _launchd_weekday(), "Hour": HOUR, "Minute": MINUTE}
    _write_plist(PLIST, start_calendar=cal)
    subprocess.run(["launchctl", "unload", str(PLIST)], capture_output=True)
    r = subprocess.run(["launchctl", "load", str(PLIST)], capture_output=True, text=True)
    if r.returncode != 0:
        print("launchctl load 失败：", r.stderr[:200])
        return 1
    print(f"✅ 已安装定时任务：每周{['一','二','三','四','五','六','日'][WEEKDAY]} {HOUR:02d}:{MINUTE:02d}；plist={PLIST}")
    return 0


def uninstall() -> int:
    subprocess.run(["launchctl", "unload", str(PLIST)], capture_output=True)
    if PLIST.exists():
        PLIST.unlink()
    print("已卸载本 Skill 的 LaunchAgent。")
    return 0


def validate_once() -> int:
    """建 1 分钟后触发的一次性任务，等待执行，校验日志后清理。"""
    AGENTS_DIR.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    marker = f"validate-{datetime.datetime.now():%Y%m%d%H%M%S}"
    if LOG.exists():
        LOG.write_text("", encoding="utf-8")

    one_shot = AGENTS_DIR / f"{LABEL}.once.plist"
    _write_plist(one_shot, start_interval=60, extra_args=["--mock"])

    subprocess.run(["launchctl", "unload", str(one_shot)], capture_output=True)
    r = subprocess.run(["launchctl", "load", str(one_shot)], capture_output=True, text=True)
    if r.returncode != 0:
        print("一次性任务加载失败：", r.stderr[:200])
        return 1
    print(f"已登记一次性任务，约 60 秒后触发（marker={marker}），等待执行…")

    # 等待最多 150 秒，日志出现“同步结束”即视为触发成功
    ok = False
    for _ in range(30):
        time.sleep(5)
        if LOG.exists() and ("同步结束" in LOG.read_text(encoding="utf-8", errors="ignore")
                             or "验收结果" in LOG.read_text(encoding="utf-8", errors="ignore")):
            ok = True
            break

    subprocess.run(["launchctl", "unload", str(one_shot)], capture_output=True)
    if one_shot.exists():
        one_shot.unlink()

    if ok:
        print("✅ 一次性定时任务验证通过：脚本已被 launchd 触发执行。")
        return 0
    print("✗ 一次性定时任务未在等待窗口内执行，需进一步排查日志：", LOG)
    return 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--validate-once", action="store_true")
    ap.add_argument("--config", default="", help="配置文件路径（与其它脚本口径一致，可选）")
    args = ap.parse_args()

    _load_config(args.config)

    if args.install:
        return install()
    if args.uninstall:
        return uninstall()
    if args.validate_once:
        return validate_once()
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
