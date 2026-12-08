#!/usr/bin/env python3
"""benchmark-monitor 首次自检：逐项检查，缺哪项只给哪一项的补救说明。

用法：
  python3 scripts/precheck.py              # 按顺序检查，遇到第一个缺项即停止
  python3 scripts/precheck.py --json      # 机器可读结果
  python3 scripts/precheck.py --item tikhub_key   # 只检查某一项
  python3 scripts/precheck.py --all        # 全部跑完并汇报每一项（不停在第一项）

退出码：0 全部通过；2 存在缺项；1 内部错误。
"""
import argparse
import json
import shutil
import subprocess
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from _common import load_config, mask, parse_json_out, run_cli, _clean_lark_env

ITEMS = ["getnote_installed", "getnote_login", "tikhub_key", "feishu_login"]

REMEDY = {
    "getnote_installed": {
        "title": "✅ 得到大脑（原 Get 笔记）CLI 还没安装",
        "action": "🤖 由 AI 后台安装，你不用动手。把这段话发给 AI：\"请帮我安装得到大脑 AI 技能并完成配置\"。\n官方页面：https://www.biji.com/openapi?tab=skill 。兜底命令（官方底层安装方式待核实）：`npm install -g @getnote/cli`。装好后回复\"继续\"。",
        "ref": "references/getnote-cli.md",
    },
    "getnote_login": {
        "title": "✅ 得到大脑还没授权",
        "action": "👤 需要你在弹出的授权窗口点一下同意。把这段话发给 AI：\"帮我登录得到大脑\"。\nAI 执行 `getnote auth login` 并唤起授权窗口；你同意后回复\"继续\"。凭证由 CLI 自动管理，不需要你去开放平台创建 Key。",
        "ref": "references/getnote-cli.md",
    },
    "tikhub_key": {
        "title": "✅ TikHub API Key 还没配置",
        "action": "👤 先准备好梯子，打开 https://tikhub.io 注册并登录，在控制台创建一个 API Key（权限全选、有效期尽量长），把 Key 填到本 Skill 的 config.json 字段 tikhub_api_key（或设环境变量 TIKHUB_API_KEY）。填好后回复\"继续\"。",
        "ref": "references/tikhub-setup.md",
    },
    "feishu_login": {
        "title": "✅ 飞书还没授权登录",
        "action": "👤 在当前 AI 客户端里重新完成飞书授权（首次调用飞书能力时通常会弹出浏览器/扫码授权）；授权完成后回复\"继续\"。注意：lark-cli 没有独立的 login 子命令（实测 `lark-cli login` 报 unknown command）。",
        "ref": "references/install-platforms.md",
    },
}


def check_getnote_installed(cfg: dict) -> tuple[bool, str]:
    if shutil.which("getnote"):
        return True, f"getnote 路径：{shutil.which('getnote')}"
    return False, "未找到 getnote 命令"


def check_getnote_login(cfg: dict) -> tuple[bool, str]:
    r = run_cli(["getnote", "auth", "status"], timeout=30)
    if r.returncode == 0 and "Authenticated" in (r.stdout or ""):
        return True, "得到大脑已登录"
    gn = cfg.get("getnote", {})
    if gn.get("api_key") and gn.get("client_id"):
        return True, "已读取本机得到大脑配置（脱敏：api_key=%s）" % mask(gn["api_key"])
    return False, r.stderr.strip()[:120] or "未登录或缺少 api_key/client_id"


def check_tikhub_key(cfg: dict) -> tuple[bool, str]:
    key = (cfg.get("tikhub_api_key") or "").strip()
    if key:
        return True, "TikHub Key 已配置（脱敏：%s）" % mask(key)
    return False, "config.json 与环境变量 TIKHUB_API_KEY 均未提供 Key"


def check_feishu_login(cfg: dict) -> tuple[bool, str]:
    r = subprocess.run(["lark-cli", "contact", "+get-user", "--as", "user"],
                       capture_output=True, text=True, timeout=30, env=_clean_lark_env())
    d = parse_json_out(r.stdout)
    if d and d.get("ok") is True:
        user = (d.get("data") or {}).get("user") or {}
        return True, "飞书已登录：%s" % (user.get("name") or user.get("en_name") or "当前用户")
    return False, (r.stderr or r.stdout).strip()[:160]


CHECKS = {
    "getnote_installed": check_getnote_installed,
    "getnote_login": check_getnote_login,
    "tikhub_key": check_tikhub_key,
    "feishu_login": check_feishu_login,
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--item", choices=ITEMS, help="只检查某一项")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--all", action="store_true", help="跑完所有项，不停在第一个缺项")
    ap.add_argument("--config", default="")
    args = ap.parse_args()

    cfg = load_config(args.config)
    targets = [args.item] if args.item else ITEMS

    results = []
    first_fail = None
    for item in targets:
        ok, detail = CHECKS[item](cfg)
        results.append({"item": item, "ok": ok, "detail": detail})
        if not ok and first_fail is None:
            first_fail = item
        if not ok and not args.all and not args.item:
            break

    if args.json:
        print(json.dumps({"results": results, "passed": first_fail is None}, ensure_ascii=False, indent=2))
    else:
        labels = {
            "getnote_installed": "得到大脑 CLI 安装",
            "getnote_login": "得到大脑 授权",
            "tikhub_key": "TikHub API Key 配置",
            "feishu_login": "飞书授权登录",
        }
        for i, r in enumerate(results, 1):
            mark = "✅ 通过" if r["ok"] else "✗ 缺失"
            print(f"[{i}/{len(targets)}] {labels[r['item']]} ... {mark}")
            print(f"       {r['detail']}")
        if first_fail:
            rem = REMEDY[first_fail]
            print("\n--- 需要你补这一项（仅此一步） ---")
            print(rem["title"])
            print(rem["action"])
            print(f"参考文档：{rem['ref']}")
            print("补齐后回复\"继续\"，再接着自检下一项。")

    return 0 if first_fail is None else 2


if __name__ == "__main__":
    sys.exit(main())
