#!/usr/bin/env python3
"""定时入口：自检 → 建表/知识库订阅（幂等）→ 抓取对齐去重写入。

示例：
  python3 scripts/weekly_sync.py --blogger 姜胡说
  python3 scripts/weekly_sync.py --dry-run        # 自检 + 流程预演，不写飞书
  python3 scripts/weekly_sync.py --mock            # 用示例数据跑通链路
"""
import argparse
import os
import subprocess
import sys
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def step(label: str, argv: list[str]) -> int:
    print(f"\n=== {label} ===", flush=True)
    r = subprocess.run([sys.executable] + argv, cwd=ROOT)
    if r.returncode != 0:
        print(f"步骤失败：{label}（exit={r.returncode}）", flush=True)
    return r.returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="")
    ap.add_argument("--blogger", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--skip-setup", action="store_true", help="跳过建表/订阅，直接抓取写入")
    args = ap.parse_args()

    common = []
    if args.config:
        common += ["--config", args.config]
    if args.blogger:
        common += ["--blogger", args.blogger]

    # 1) 自检（只读）；mock 链路验证跳过
    if not args.mock:
        rc = step("环境自检", [os.path.join(HERE, "precheck.py")] + common)
        if rc != 0:
            print("自检未通过：请先按提示补齐缺项，再重新运行。")
            return rc

    # 2) AI 代做：建飞书表 / 建知识库订阅（幂等）
    if not args.skip_setup and not args.mock:
        if step("创建/核对飞书表", [os.path.join(HERE, "setup_base.py")] + common) != 0:
            return 1
        if step("创建知识库并订阅博主", [os.path.join(HERE, "setup_kb.py")] + common) != 0:
            return 1

    # 3) 抓取 + 对齐 + 去重 + 写入
    collect = [os.path.join(HERE, "collect_and_write.py")] + common
    if args.dry_run:
        collect.append("--dry-run")
    if args.mock:
        collect.append("--mock")
    rc = step("抓取并写入", collect)

    print(f"\n[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] 同步结束。")
    return rc


if __name__ == "__main__":
    sys.exit(main())
