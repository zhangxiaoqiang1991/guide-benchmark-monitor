#!/usr/bin/env python3
"""定时任务安装 / 卸载 / 一次性触发验证（macOS launchd）。

正式任务：每周五 10:00 跑 weekly_sync.py。
注意：本脚本只管理本 Skill 自己的临时/正式任务，不触碰用户已有的云端定时任务。

用法：
  python3 scripts/schedule_task.py --install          # 安装每周五 10:00 的 LaunchAgent
  python3 scripts/schedule_task.py --uninstall        # 卸载本 Skill 的 LaunchAgent
  python3 scripts/schedule_task.py --validate-once    # 建一个 1 分钟后触发的一次性任务，
                                                       # 等待执行后校验日志并清理
"""
import argparse
import datetime
import os
import plistlib
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABEL = "com.guide-benchmark-monitor.weekly"
AGENTS_DIR = Path.home() / "Library" / "LaunchAgents"
PLIST = AGENTS_DIR / f"{LABEL}.plist"
LOG = ROOT / "logs" / "weekly_sync.log"


def _sync_args() -> list[str]:
    return [sys.executable, str(ROOT / "scripts" / "weekly_sync.py")]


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
    # 每周五 10:00（launchd Weekday：周一=1 … 周五=5）
    _write_plist(PLIST, start_calendar={"Weekday": 5, "Hour": 10, "Minute": 0})
    subprocess.run(["launchctl", "unload", str(PLIST)], capture_output=True)
    r = subprocess.run(["launchctl", "load", str(PLIST)], capture_output=True, text=True)
    if r.returncode != 0:
        print("launchctl load 失败：", r.stderr[:200])
        return 1
    print(f"已安装定时任务：每周五 10:00；plist={PLIST}；日志={LOG}")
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
    _write_plist(one_shot, start_interval=60, extra_args=["--mock", "--skip-setup"])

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
        if LOG.exists() and "同步结束" in LOG.read_text(encoding="utf-8", errors="ignore"):
            ok = True
            break

    subprocess.run(["launchctl", "unload", str(one_shot)], capture_output=True)
    if one_shot.exists():
        one_shot.unlink()

    if ok:
        print("一次性定时任务验证通过：脚本已被 launchd 触发执行。")
        return 0
    print("一次性定时任务未在等待窗口内执行，需进一步排查日志：", LOG)
    return 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--validate-once", action="store_true")
    args = ap.parse_args()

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
