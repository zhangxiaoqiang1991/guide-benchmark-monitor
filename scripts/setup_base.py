#!/usr/bin/env python3
"""AI 代做：在飞书新建「对标监控」Base 与表，并把 base_token/table_id 写回 config.json。

幂等：config 里已有 base_token/table_id 时先校验，存在就不重复建。
绝不写用户既有生产 Base（本脚本只创建新 Base）。

用法：
  python3 scripts/setup_base.py [--name 对标监控] [--dry-run]
"""
import argparse
import json
import subprocess
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from _common import load_config, parse_json_out, save_config, _clean_lark_env

FIELDS = [
    {"name": "视频标题", "type": "text"},
    {"name": "博主名称", "type": "text"},
    {"name": "视频链接", "type": "text", "style": {"type": "url"}},
    {"name": "发布日期", "type": "datetime", "style": {"format": "yyyy-MM-dd"}},
    {"name": "口播全文", "type": "text"},
    {"name": "点赞数", "type": "number", "style": {"type": "plain", "precision": 0}},
    {"name": "评论数", "type": "number", "style": {"type": "plain", "precision": 0}},
    {"name": "转发数", "type": "number", "style": {"type": "plain", "precision": 0}},
    {"name": "作品ID", "type": "text"},
    {"name": "备注", "type": "text"},
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="")
    ap.add_argument("--name", default="对标监控")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cfg = load_config(args.config)
    fs = cfg.get("feishu", {})

    # 已有坐标：校验存在性
    if fs.get("base_token") and fs.get("table_id"):
        r = subprocess.run(
            ["lark-cli", "base", "+base-get", "--base-token", fs["base_token"], "--as", "user"],
            capture_output=True, text=True, timeout=30, env=_clean_lark_env(),
        )
        d = parse_json_out(r.stdout)
        if d and d.get("ok") is not False:
            print(f"已存在飞书 Base：{fs['base_token']} / 表 {fs['table_id']}，跳过新建。")
            return 0
        print("既有坐标校验失败，继续新建。")

    fields_json = json.dumps(FIELDS, ensure_ascii=False)
    cmd = [
        "lark-cli", "base", "+base-create",
        "--name", args.name,
        "--table-name", args.name,
        "--fields", fields_json,
        "--time-zone", "Asia/Shanghai",
        "--as", "user",
    ]
    if args.dry_run:
        print("[dry-run] 将执行：", " ".join(cmd[:6]), "... --fields <schema>")
        return 0

    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, env=_clean_lark_env())
    d = parse_json_out(r.stdout)
    if not d or d.get("ok") is False:
        print("建 Base 失败：", (r.stderr or r.stdout)[:400])
        return 1

    data = d.get("data") or {}
    base = data.get("base") or {}
    table = data.get("table") or {}
    base_token = base.get("base_token") or base.get("app_token") or data.get("base_token")
    table_id = table.get("table_id") or table.get("id") or data.get("table_id")
    if not base_token or not table_id:
        print("返回结果未解析到 base_token/table_id，原始返回：", r.stdout[:500])
        return 1

    cfg["feishu"] = {**fs, "base_token": base_token, "table_id": table_id}
    save_config(cfg, args.config)
    ret_url = base.get("url") or base.get("link") or data.get("url")
    base_url = (fs.get("base_url") or "https://feishu.doubao.com").rstrip("/")
    link = ret_url or f"{base_url}/base/{base_token}?table={table_id}"
    print(f"飞书 Base 已创建：base_token={base_token} table_id={table_id}")
    print(f"打开链接：{link}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
