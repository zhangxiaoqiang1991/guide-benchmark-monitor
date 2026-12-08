#!/usr/bin/env python3
"""一键总入口：说一句「帮我搭建对标监控」即跑完整流程。

流程边界（代码与 SKILL.md 一致）：
  串行 0  环境自检（门槛：TikHub Key、飞书授权；得到大脑由下一步处理）
  串行 1  得到大脑（原 Get 笔记）安装与授权：未装由 AI 装，未登录由 AI 发起授权弹窗
          （阻塞后续订阅与取文稿，必须先完成）
  并行 2  建飞书表 / 建知识库并订阅博主 / 配置每周定时任务（互不依赖，并发执行，失败互不阻塞）
  串行 3  首次抓取、对齐、去重、写入表格（依赖并行阶段产物）
  收尾    给出验收结果：表格链接、写入条数、下次自动运行时间

断点续跑：每步状态写入 .state.json；重跑时已 ✅ 通过的步骤跳过，只重做失败/未做的步骤。

用法：
  python3 scripts/one_click.py              # 一键全流程
  python3 scripts/one_click.py --status      # 查看每步状态
  python3 scripts/one_click.py --dry-run    # 预演，不写飞书
  python3 scripts/one_click.py --mock       # 内置示例数据跑通链路，不发网络请求
  python3 scripts/one_click.py --force       # 忽略断点状态，从头重跑
"""
import argparse
import datetime
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

sys.path.insert(0, HERE)
from _common import (load_config, load_state, save_state, set_step, step_ok,
                     reset_state, parse_json_out, run_cli, _clean_lark_env)

# 并行阶段：互不依赖，可同时跑
PARALLEL_STEPS = {
    "setup_base": ["setup_base.py"],
    "setup_kb": ["setup_kb.py"],
    "schedule": ["schedule_task.py", "--install"],
}

# 自检门槛里必须本人补齐的硬项；得到大脑安装/登录由 gb_auth 步骤处理
GATE_ITEMS = ["tikhub_key", "feishu_login"]

STEP_LABELS = {
    "precheck": "环境自检",
    "gb_auth": "得到大脑安装与授权",
    "setup_base": "建飞书表",
    "setup_kb": "建知识库并订阅博主",
    "schedule": "配置定时任务",
    "collect": "首次抓取并写入表格",
}

def _run(script_argv: list[str], extra: list[str], timeout: int) -> tuple[int, str, str]:
    argv = [sys.executable, os.path.join(HERE, script_argv[0])] + script_argv[1:] + extra
    r = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def print_opening() -> None:
    print("=== 接下来会发生什么 ===", flush=True)
    print("🤖 我先自检环境；你只需要两件事 👤：给 TikHub API Key、在弹出的授权窗口点一下同意。")
    print("🤖 得到大脑（原 Get 笔记）没装我来装、没登录我来发起授权；你不用自己装任何东西。")
    print("🤖 授权就绪后，下面三件事同时进行（并行）：建飞书表、建知识库并订阅博主、配好每周定时任务。")
    print("🤖 等上面就绪后，再串行跑首次抓取并写入表格。")
    print("🤖 跑完直接给你：表格链接、写入条数、下次自动运行时间。中途不会再反复问你。")
    print(flush=True)


def next_run(cfg: dict) -> str:
    s = cfg.get("schedule", {})
    wd = int(s.get("weekday", 4))
    hh = int(s.get("hour", 10))
    mm = int(s.get("minute", 0))
    now = datetime.datetime.now()
    days = (wd - now.weekday()) % 7
    cand = now + datetime.timedelta(days=days)
    cand = cand.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if cand <= now:
        cand += datetime.timedelta(days=7)
    return cand.strftime("%Y-%m-%d %H:%M 周" + ["一", "二", "三", "四", "五", "六", "日"][wd])


def detect_env(cfg: dict) -> list[tuple[str, bool, str]]:
    """运行开始时自动检测本机环境，返回 (项目, 是否正常, 说明)。"""
    items: list[tuple[str, bool, str]] = []

    # 得到大脑 CLI 安装与可用性（不设拍脑袋的最低版本号；以命令能否正常执行为准）
    gb_path = shutil.which("getnote")
    if gb_path:
        v = run_cli(["getnote", "version"], timeout=15)
        ver_out = (v.stdout or "").strip().splitlines()[0] if v.stdout.strip() else ""
        mv = re.search(r"\d+\.\d+\.\d+", ver_out)
        ver = mv.group(0) if mv else ver_out
        items.append(("得到大脑 CLI", v.returncode == 0, f"版本 {ver}" if ver else "已安装，命令可执行"))
    else:
        items.append(("得到大脑 CLI", False, "未安装"))

    # 得到大脑授权
    rs = run_cli(["getnote", "auth", "status"], timeout=15)
    authed = "Authenticated" in (rs.stdout or "")
    items.append(("得到大脑授权", authed, "已授权" if authed else "未授权"))

    # TikHub Key
    key = (cfg.get("tikhub_api_key") or "").strip()
    items.append(("TikHub Key", bool(key), "已配置" if key else "未配置"))

    # 飞书登录
    rf = subprocess.run(["lark-cli", "contact", "+get-user", "--as", "user"],
                        capture_output=True, text=True, timeout=20, env=_clean_lark_env())
    df = parse_json_out(rf.stdout)
    feishu_ok = bool(df and df.get("ok") is True)
    items.append(("飞书登录", feishu_ok, "已登录" if feishu_ok else "未登录"))

    # 运行时依赖
    items.append(("Python 运行时", bool(shutil.which("python3")), sys.version.split()[0]))
    return items


def print_env_checklist(cfg: dict) -> None:
    print("=== 本机环境检测 ===", flush=True)
    for label, ok, detail in detect_env(cfg):
        print(f"{'✅' if ok else '✗'} {label}：{detail}")
    print(flush=True)


def run_precheck(cfg, state, extra, force: bool, mock: bool) -> bool:
    if mock:
        set_step(state, "precheck", "skipped", "mock 跳过自检")
        print("✅ 环境自检（mock 跳过）")
        return True
    if step_ok(state, "precheck") and not force:
        print("✅ 环境自检（断点跳过）")
        return True
    rc, out, err = _run(["precheck.py"], extra + ["--json"], timeout=60)
    d = parse_json_out(out)
    results = {x["item"]: x for x in (d or {}).get("results", [])}
    hard_missing = [it for it in GATE_ITEMS if not results.get(it, {}).get("ok")]
    if not hard_missing:
        set_step(state, "precheck", "ok", "门槛项通过")
        print("✅ 环境自检通过")
        return True
    set_step(state, "precheck", "failed", "缺：" + ",".join(hard_missing))
    print("✗ 环境自检未通过，只需补齐下面这几项，补完再对我说「继续」：")
    for it in hard_missing:
        print("  -", results.get(it, {}).get("detail", it))
    return False


def ensure_gb(cfg, state, force: bool, mock: bool) -> bool:
    """得到大脑安装与授权（串行阻塞，订阅与取文稿都依赖它）。"""
    if step_ok(state, "gb_auth") and not force:
        print("✅ 得到大脑安装与授权（断点跳过）")
        return True
    if mock:
        set_step(state, "gb_auth", "skipped", "mock 跳过")
        print("✅ 得到大脑安装与授权（mock 跳过）")
        return True

    # 1) 未安装：由 AI 按官方一句话安装；脚本兜底 npm 包（官方底层命令待核实）
    if not shutil.which("getnote"):
        print("🤖 得到大脑未安装，AI 后台安装中…")
        r = subprocess.run(["npm", "install", "-g", "@getnote/cli"],
                           capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            set_step(state, "gb_auth", "failed", (r.stderr or r.stdout)[:200])
            print("✗ 得到大脑安装失败：", (r.stderr or r.stdout)[:160])
            return False

    # 2) 未登录：AI 发起授权，弹浏览器请用户点同意（用户唯一动作）
    r = run_cli(["getnote", "auth", "status"], timeout=30)
    if "Authenticated" in (r.stdout or ""):
        set_step(state, "gb_auth", "ok", "已安装并授权")
        print("✅ 得到大脑已安装并授权")
        return True

    print("👤 请在弹出的授权窗口点一下同意（AI 正在发起 `getnote auth login`）…")
    login = subprocess.run(["getnote", "auth", "login"], capture_output=True, text=True, timeout=180)
    r2 = run_cli(["getnote", "auth", "status"], timeout=30)
    if "Authenticated" in (r2.stdout or ""):
        set_step(state, "gb_auth", "ok", "授权完成")
        print("✅ 得到大脑授权完成")
        return True
    set_step(state, "gb_auth", "failed", (login.stderr or r2.stderr or "授权未通过")[:200])
    print("✗ 得到大脑授权未通过：", (login.stderr or r2.stderr)[:160])
    return False


def run_parallel(cfg, state, extra, force: bool, mock: bool) -> None:
    todo = {k: v for k, v in PARALLEL_STEPS.items() if force or not step_ok(state, k)}
    if not todo:
        print("✅ 并行阶段（断点全部跳过）")
        return
    if mock:
        for k in todo:
            set_step(state, k, "skipped", "mock 跳过实际执行")
        print("🤖 [mock] 并行阶段不实际执行")
        return

    def worker(name: str, argv: list[str]):
        rc, out, err = _run(argv, extra, timeout=180)
        return name, rc, out, err

    print(f"🤖 并行开始：{', '.join(STEP_LABELS[k] for k in todo)}", flush=True)
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(worker, k, v): k for k, v in todo.items()}
        for fut in as_completed(futs):
            name, rc, out, err = fut.result()
            if rc == 0:
                set_step(state, name, "ok", out[:200])
                print(f"✅ {STEP_LABELS[name]} 完成")
            else:
                set_step(state, name, "failed", (err or out)[:200])
                print(f"✗ {STEP_LABELS[name]} 失败（不阻塞其他并行项）：{(err or out)[:160]}")


def run_serial(cfg, state, extra, force: bool, mock: bool, dry_run: bool) -> int:
    if not force and step_ok(state, "collect"):
        print("✅ 首次抓取写入（断点跳过）")
        return 0
    argv_extra = list(extra)
    if mock:
        argv_extra.append("--mock")
    if dry_run:
        argv_extra.append("--dry-run")
    rc, out, err = _run(["collect_and_write.py"], argv_extra, timeout=600)
    if rc == 0:
        if mock:
            set_step(state, "collect", "skipped", "mock 跳过实际写入")
        else:
            set_step(state, "collect", "ok", out[:300])
        print("✅ 首次抓取并写入完成")
        tail = parse_json_out(out)
        result = state.setdefault("result", {})
        if tail:
            for key in ("written", "todo", "duplicates"):
                if key in tail:
                    result[key] = tail[key]
            stats = tail.get("stats") or {}
            for key in ("matched_strict", "matched_weak", "interactive", "transcript_only"):
                if key in stats:
                    result[key] = stats[key]
        save_state(state)
    else:
        set_step(state, "collect", "failed", (err or out)[:200])
        print(f"✗ 首次抓取写入失败：{(err or out)[:160]}")
    print(out)
    return rc


def report(cfg, state) -> None:
    fe = cfg.get("feishu", {})
    base, table = fe.get("base_token", ""), fe.get("table_id", "")
    base_url = (fe.get("base_url") or "https://feishu.doubao.com").rstrip("/")
    written = (state.get("result") or {}).get("written", "")
    steps = state.get("steps", {})
    schedule_st = (steps.get("schedule") or {}).get("status", "未做")
    collect_st = (steps.get("collect") or {}).get("status", "未做")

    print("\n=== 验收结果 ===")
    if base and table:
        print(f"✅ 表格链接：{base_url}/base/{base}?table={table}")
    else:
        print("• 尚未生成可写表格（建表步骤未通过）")

    if collect_st == "ok" and written not in ("", 0):
        print(f"✅ 本次写入条数：{written}")
    elif collect_st == "failed":
        print("✗ 首次抓取写入未通过，本次没有确认写入条数")
    else:
        print("• 本次无新增作品（写入 0 条）")

    if schedule_st == "ok":
        print(f"✅ 下次自动运行：{next_run(cfg)}（每周五 10:00）")
    else:
        print("✗ 定时任务未配置成功，不会自动运行；可重跑或让 AI 排查 schedule 步骤")

    print("\n各步状态：")
    for k, label in STEP_LABELS.items():
        st = (state.get("steps", {}).get(k) or {}).get("status", "未做")
        mark = {"ok": "✅ 通过", "failed": "✗ 失败", "skipped": "• mock 跳过"}.get(st, "• " + st)
        print(f"  {mark}  {label}")


def show_status(state) -> None:
    print("=== 断点状态 ===")
    for k, label in STEP_LABELS.items():
        step = state.get("steps", {}).get(k) or {}
        st = step.get("status", "未做")
        mark = {"ok": "✅ 通过", "failed": "✗ 失败", "skipped": "• mock 跳过"}.get(st, "• " + st)
        detail = step.get("detail", "")
        print(f"{mark}  {label}  {('— ' + detail) if detail else ''}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="")
    ap.add_argument("--blogger", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--force", action="store_true", help="忽略断点状态，从头重跑")
    ap.add_argument("--status", action="store_true", help="只查看状态")
    args = ap.parse_args()

    cfg = load_config(args.config)
    state = load_state()

    if args.status:
        show_status(state)
        return 0
    if args.force:
        reset_state()
        state = load_state()

    extra = []
    if args.config:
        extra += ["--config", args.config]
    if args.blogger:
        extra += ["--blogger", args.blogger]

    print_opening()
    print_env_checklist(cfg)

    # 串行 0：自检门槛
    if not run_precheck(cfg, state, extra, args.force, args.mock):
        report(cfg, state)
        return 2

    # 串行 1：得到大脑安装与授权（阻塞后续）
    if not ensure_gb(cfg, state, args.force, args.mock):
        report(cfg, state)
        return 2

    # 并行 2：互不依赖
    run_parallel(cfg, state, extra, args.force, args.mock)

    # setup_base 会把新建的 base/table 写回配置文件，这里重载以刷新内存坐标，
    # 避免验收结果给出的链接与实际写入的表不一致。
    cfg = load_config(args.config)

    # 串行 3：抓取写入
    rc = run_serial(cfg, state, extra, args.force, args.mock, args.dry_run)

    report(cfg, state)
    return rc


if __name__ == "__main__":
    sys.exit(main())
