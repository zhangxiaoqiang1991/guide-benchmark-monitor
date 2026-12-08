#!/usr/bin/env python3
"""AI 代做：在 Get 笔记创建知识库并订阅对标抖音博主，把 topic_id/follow_id 写回 config.json。

依赖 getnote CLI v1.6.0+（命令：kb create / kb blogger-follow）。
旧版本先提示执行 `getnote update`。

用法：
  python3 scripts/setup_kb.py [--blogger 姜胡说] [--dry-run]
"""
import argparse
import json
import shutil
import subprocess
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from _common import load_config, parse_json_out, save_config


def cli(*argv, timeout=60):
    return subprocess.run(["getnote", *argv], capture_output=True, text=True, timeout=timeout)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="")
    ap.add_argument("--blogger", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cfg = load_config(args.config)
    bloggers = [b for b in cfg["bloggers"] if not args.blogger or b["name"] == args.blogger]
    if not shutil.which("getnote"):
        print("未安装 getnote CLI，先跑 precheck 补安装项。")
        return 2

    # 版本/能力探测
    cap = cli("capabilities", timeout=30)
    has_kb_create = "kb create" in (cap.stdout or "")
    if not has_kb_create:
        print("当前 getnote 版本不含知识库命令，请先执行：getnote update，更新后重试。")
        return 2

    for b in bloggers:
        name, sec = b["name"], b.get("sec_uid", "")
        topic_id = b.get("topic_id", "")
        follow_id = b.get("follow_id", "")

        if not topic_id:
            if args.dry_run:
                print(f"[dry-run] 将创建知识库并订阅 {name}")
                continue
            r = cli("kb", "create", "对标监控", "-o", "json")
            d = parse_json_out(r.stdout)
            if not d or (d.get("success") is False):
                print(f"[{name}] 创建知识库失败：{(r.stderr or r.stdout)[:300]}")
                return 1
            data = d.get("data") or {}
            topic_id = data.get("topic_id") or data.get("id") or ""
            b["topic_id"] = topic_id
            print(f"[{name}] 知识库 topic_id={topic_id}")

        if not follow_id and sec:
            link = f"https://www.douyin.com/user/{sec}"
            if args.dry_run:
                print(f"[dry-run] 将订阅 {name} -> {link}")
                continue
            r = cli("kb", "blogger-follow", topic_id, link, "-o", "json")
            d = parse_json_out(r.stdout)
            if not d or (d.get("success") is False):
                print(f"[{name}] 订阅失败：{(r.stderr or r.stdout)[:300]}")
                return 1
            data = d.get("data") or {}
            follow_id = str(data.get("follow_id") or data.get("id") or "")
            b["follow_id"] = follow_id
            print(f"[{name}] 已订阅 follow_id={follow_id}")

    save_config(cfg, args.config)
    print("知识库/订阅步骤完成。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
