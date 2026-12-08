#!/usr/bin/env python3
"""AI 代做：在得到大脑创建知识库并订阅对标抖音博主，把 topic_id/follow_id 写回 config.json。

依赖 getnote CLI（命令：kb create / kb blogger-follow / bloggers）。
返回结构不固定时，用列表回查解析 topic_id / follow_id，避免解析落空。

用法：
  python3 scripts/setup_kb.py [--blogger 姜胡说] [--dry-run]
"""
import argparse
import shutil
import subprocess
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from _common import load_config, parse_json_out, save_config


def cli(*argv, timeout=60):
    return subprocess.run(["getnote", *argv], capture_output=True, text=True, timeout=timeout)


def list_topics() -> list[dict]:
    r = cli("kbs", "-o", "json")
    d = parse_json_out(r.stdout) or {}
    return (d.get("data") or {}).get("topics") or []


def list_bloggers(topic_id: str) -> list[dict]:
    r = cli("kb", "bloggers", topic_id, "-o", "json")
    d = parse_json_out(r.stdout) or {}
    return (d.get("data") or {}).get("bloggers") or []


def resolve_topic(name: str) -> str:
    for t in list_topics():
        if t.get("name") == name:
            return t.get("topic_id") or t.get("id") or ""
    return ""


def resolve_follow(topic_id: str, account_name: str) -> str:
    for g in list_bloggers(topic_id):
        if g.get("account_name") == account_name:
            return str(g.get("follow_id") or g.get("follow_id_str") or "")
    return ""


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
    if "kb create" not in (cap.stdout or ""):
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
            topic_id = resolve_topic("对标监控")
            if not topic_id:
                r = cli("kb", "create", "对标监控", "-o", "json")
                d = parse_json_out(r.stdout)
                if not d or d.get("success") is False:
                    print(f"[{name}] 创建知识库失败：{(r.stderr or r.stdout)[:300]}")
                    return 1
                topic_id = resolve_topic("对标监控")
            if not topic_id:
                print(f"[{name}] 知识库创建后未回查到 topic_id")
                return 1
            b["topic_id"] = topic_id
            print(f"[{name}] 知识库 topic_id={topic_id}")

        if not follow_id and sec:
            link = b.get("douyin_url") or f"https://www.douyin.com/user/{sec}"
            if args.dry_run:
                print(f"[dry-run] 将订阅 {name} -> {link}")
                continue
            r = cli("kb", "blogger-follow", topic_id, link, "-o", "json")
            d = parse_json_out(r.stdout)
            if not d or d.get("success") is False:
                print(f"[{name}] 订阅失败：{(r.stderr or r.stdout)[:300]}")
                return 1
            follow_id = resolve_follow(topic_id, name)
            if not follow_id:
                print(f"[{name}] 订阅后未回查到 follow_id")
                return 1
            b["follow_id"] = follow_id
            print(f"[{name}] 已订阅 follow_id={follow_id}")

    save_config(cfg, args.config)
    print("知识库/订阅步骤完成。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
