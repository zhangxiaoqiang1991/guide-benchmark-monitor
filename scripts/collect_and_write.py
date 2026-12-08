#!/usr/bin/env python3
"""抓取 → 对齐 → 去重 → 写入飞书多维表格。

数据流：
  TikHub REST 拿作品元数据（标题/发布日期/点赞/评论/转发/链接）
  Get 笔记 REST 拿口播全文，按作品 ID（抖音 aweme_id）对齐合并
  读飞书表现有作品 ID 去重，新增行批量写入

密钥全部来自 config.json / 环境变量，脚本内不硬编码任何密钥。

用法：
  python3 scripts/collect_and_write.py [--blogger 姜胡说] [--limit 30]
      [--dry-run] [--mock] [--config PATH]
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from _common import load_config, lark, parse_json_out

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
TIKHUB_BASE = "https://api.tikhub.io/api/v1"
GN_BASE = "https://openapi.biji.com/open/api/v1/resource/knowledge"


# ---------- 网络 ----------

def http_get_json(url: str, headers: dict, tries: int = 4, timeout: int = 40):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode())
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"请求失败 {url[:80]}: {str(last)[:100]}")


def tikhub_posts(sec_uid: str, count: int, max_pages: int):
    posts, cursor, page = {}, 0, 0
    key = _TIKHUB_KEY
    while page < max_pages:
        page += 1
        qs = f"sec_user_id={sec_uid}&max_cursor={cursor}&count={count}"
        d = http_get_json(
            f"{TIKHUB_BASE}/douyin/app/v3/fetch_user_post_videos?{qs}",
            headers={"Authorization": f"Bearer {key}", "User-Agent": UA},
        )
        data = d.get("data") or {}
        aw = data.get("aweme_list") or []
        for a in aw:
            st = a.get("statistics") or {}
            aid = str(a.get("aweme_id") or "")
            if not aid:
                continue
            ts = a.get("create_time")
            posts[aid] = {
                "aweme_id": aid,
                "desc": (a.get("desc") or "").strip(),
                "create_time": ts,
                "publish_date": datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else "",
                "digg": st.get("digg_count") or 0,
                "comment": st.get("comment_count") or 0,
                "share": st.get("share_count") or 0,
                "url": f"https://www.douyin.com/video/{aid}",
            }
        if not data.get("has_more") or not aw:
            break
        cursor = data.get("max_cursor") or 0
        if cursor == 0:
            break
        time.sleep(0.8)
    return posts


def _gn_cli_json(argv: list[str]):
    """优先用 getnote CLI 取数；CLI 缺失/报错时返回 None 走 REST 兜底。"""
    try:
        r = subprocess.run(["getnote"] + argv, capture_output=True, text=True, timeout=45)
        d = parse_json_out(r.stdout)
        if d is not None:
            return d
    except Exception:
        pass
    return None


def gn_contents(topic_id: str, follow_id: str):
    """列出博主归档内容，返回 {aweme_id: item}。CLI 优先，REST 兜底。"""
    items, page = {}, 1
    # 1) CLI（getnote v1.6.0+）
    while True:
        d = _gn_cli_json(["kb", "blogger-contents", topic_id, follow_id, "--page", str(page), "-o", "json"])
        if d is None:
            break
        data = d.get("data") or {}
        for it in data.get("contents") or []:
            aid = extract_id(it.get("post_url") or "") or it.get("post_id_alias")
            if aid:
                items[str(aid)] = it
        if not data.get("has_more"):
            break
        page += 1
        time.sleep(0.4)
    if items:
        return items

    # 2) REST 兜底
    headers = {"Authorization": f"Bearer {_GN_KEY}", "X-Client-Id": _GN_CID}
    page = 1
    while True:
        d = http_get_json(
            f"{GN_BASE}/blogger/contents?page={page}&topic_id={topic_id}&follow_id={follow_id}",
            headers=headers,
            timeout=45,
        )
        data = d.get("data") or {}
        for it in data.get("contents") or []:
            aid = extract_id(it.get("post_url") or "") or it.get("post_id_alias")
            if aid:
                items[str(aid)] = it
        if not data.get("has_more"):
            break
        page += 1
        time.sleep(0.4)
    return items


def gn_detail(topic_id: str, post_alias: str) -> dict:
    # 1) CLI 优先
    d = _gn_cli_json(["kb", "blogger-content", topic_id, post_alias, "-o", "json"])
    if d is not None:
        data = d.get("data") or {}
        if data:
            return data
    # 2) REST 兜底
    headers = {"Authorization": f"Bearer {_GN_KEY}", "X-Client-Id": _GN_CID}
    d = http_get_json(
        f"{GN_BASE}/blogger/content/detail?topic_id={topic_id}&post_id={post_alias}",
        headers=headers,
        timeout=20,
    )
    return d.get("data") or {}


def extract_id(url: str):
    if not url:
        return None
    m = re.search(r"/(?:video|note)/(\d+)", url)
    return m.group(1) if m else None


# ---------- 飞书去重与写入 ----------

def existing_ids(base_token: str, table_id: str) -> set[str]:
    ids, off = set(), 0
    while True:
        r = lark([
            "+record-list", "--base-token", base_token, "--table-id", table_id,
            "--format", "json", "--limit", "200", "--offset", str(off),
        ])
        d = parse_json_out(r.stdout)
        if not d:
            raise RuntimeError("读取飞书表记录失败")
        data = d.get("data", {})
        items = data.get("data") or []
        fields = data.get("fields") or []
        try:
            li = fields.index("视频链接")
        except ValueError:
            li = None
        try:
            ii = fields.index("作品ID")
        except ValueError:
            ii = None
        for row in items:
            if ii is not None and len(row) > ii and row[ii]:
                ids.add(str(row[ii]))
            if li is not None and len(row) > li and row[li]:
                m = re.search(r"/(\d+)", str(row[li]))
                if m:
                    ids.add(m.group(1))
        if len(items) < 200:
            break
        off += 200
    return ids


def write_rows(base_token: str, table_id: str, rows: list[dict]) -> int:
    written = 0
    B = 100
    for i in range(0, len(rows), B):
        chunk = rows[i:i + B]
        payload = {"create_records": [r["fields"] for r in chunk]}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, dir=".") as f:
            json.dump(payload, f, ensure_ascii=False)
            fpath = f.name
        w = lark(["+record-batch-create", "--base-token", base_token, "--table-id", table_id,
                  "--json", f"@{fpath}"])
        Path(fpath).unlink(missing_ok=True)
        if w.returncode != 0:
            raise RuntimeError(f"批次 {i // B + 1} 写入失败：{(w.stderr or w.stdout)[:300]}")
        written += len(chunk)
        time.sleep(1)
    return written


# ---------- 主流程 ----------

_TIKHUB_KEY = ""
_GN_KEY = ""
_GN_CID = ""


def build_row(blogger: str, meta: dict, gn_item: dict, detail: dict) -> dict:
    media = detail.get("post_media_text") or ""
    trans = re.sub(r"\n{3,}", "\n\n", media.strip())
    title = (meta.get("desc") or "").strip() or (gn_item or {}).get("post_title") or "(无标题)"
    note_type = "图文笔记" if "/note/" in ((gn_item or {}).get("post_url") or "") else ""
    notes = [x for x in [note_type, "" if trans else "Get笔记无文稿"] if x]
    return {
        "fields": {
            "视频标题": title[:200],
            "博主名称": blogger,
            "视频链接": meta.get("url", ""),
            "发布日期": f"{meta['publish_date']} 00:00:00" if meta.get("publish_date") else "",
            "口播全文": trans[:5000],
            "点赞数": meta.get("digg"),
            "评论数": meta.get("comment"),
            "转发数": meta.get("share"),
            "作品ID": meta.get("aweme_id", ""),
            "备注": "；".join(notes),
        }
    }


MOCK_ROWS = [
    {
        "fields": {
            "视频标题": "【mock 示例】这是一条流程验证用的模拟作品",
            "博主名称": "姜胡说",
            "视频链接": "https://www.douyin.com/video/0000000000000000001",
            "发布日期": "2026-12-08 00:00:00",
            "口播全文": "（mock）这里是占位口播全文，用于验证抓取—对齐—去重—写入链路。",
            "点赞数": 1234,
            "评论数": 56,
            "转发数": 12,
            "作品ID": "0000000000000000001",
            "备注": "mock 示例数据，非真实抓取",
        }
    }
]


def main() -> int:
    global _TIKHUB_KEY, _GN_KEY, _GN_CID
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="")
    ap.add_argument("--blogger", default="")
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--dry-run", action="store_true", help="不写入飞书，只汇报将写入的行")
    ap.add_argument("--mock", action="store_true", help="用内置示例数据跑通流程，不发网络请求")
    args = ap.parse_args()

    cfg = load_config(args.config)
    _TIKHUB_KEY = (cfg.get("tikhub_api_key") or "").strip()
    _GN_KEY = cfg.get("getnote", {}).get("api_key", "")
    _GN_CID = cfg.get("getnote", {}).get("client_id", "")

    bloggers = [b for b in cfg["bloggers"] if not args.blogger or b["name"] == args.blogger]
    fetch_cfg = cfg.get("fetch", {})
    count = fetch_cfg.get("count", 30)
    max_pages = fetch_cfg.get("max_pages", 10)

    planned = []
    stats = {"tikhub": 0, "getnote": 0, "matched": 0, "duplicates": 0, "written": 0}

    if args.mock:
        planned = MOCK_ROWS
    else:
        gn_cache = {}
        for b in bloggers:
            name = b["name"]
            print(f"== {name} ==", flush=True)
            posts = tikhub_posts(b["sec_uid"], count, max_pages) if b.get("sec_uid") else {}
            stats["tikhub"] += len(posts)

            gn_map = {}
            contents = {}
            if b.get("topic_id") and b.get("follow_id") and _GN_KEY:
                contents = gn_contents(b["topic_id"], b["follow_id"])
                stats["getnote"] += len(contents)
                details = {}
                with ThreadPoolExecutor(max_workers=fetch_cfg.get("transcript_workers", 3)) as ex:
                    futs = {ex.submit(gn_detail, b["topic_id"], it["post_id_alias"]): it["post_id_alias"]
                            for it in contents.values()}
                    for fut in as_completed(futs):
                        alias = futs[fut]
                        try:
                            details[alias] = fut.result()
                        except Exception:
                            details[alias] = {}
                gn_map = {aid: (it, details.get(it["post_id_alias"], {})) for aid, it in contents.items()}
            gn_cache[name] = contents

            for aid, meta in posts.items():
                it, detail = gn_map.get(aid, (None, {}))
                planned.append(build_row(name, meta, it, detail))

        # Get 笔记有、TikHub 缺元数据的补充行（复用上面已取的 contents）
        for b in bloggers:
            contents = gn_cache.get(b["name"], {})
            for aid, it in contents.items():
                if any(r["fields"]["作品ID"] == aid for r in planned):
                    continue
                detail = gn_detail(b["topic_id"], it["post_id_alias"])
                planned.append(build_row(b["name"], {"aweme_id": aid, "url": it.get("post_url", ""),
                                                       "publish_date": (it.get("post_publish_time") or "")[:10]},
                                          it, detail))

    # 去重：对照飞书表现有 ID
    base_token = cfg.get("feishu", {}).get("base_token")
    table_id = cfg.get("feishu", {}).get("table_id")
    existing = set()
    if base_token and table_id and not args.mock:
        existing = existing_ids(base_token, table_id)

    todo = [r for r in planned if r["fields"]["作品ID"] not in existing]
    stats["duplicates"] = len(planned) - len(todo)

    if args.dry_run:
        print(json.dumps({"dry_run": True, "planned": len(planned), "todo": len(todo),
                          "duplicates": stats["duplicates"],
                          "sample": [r["fields"] for r in todo[:5]]}, ensure_ascii=False, indent=2))
        print(f"[dry-run] 不写入飞书；待写入 {len(todo)} 行，跳过重复 {stats['duplicates']} 行。")
        return 0

    if not todo:
        print("没有新增作品。")
        return 0

    if args.mock:
        print(f"[mock] 将写入 {len(todo)} 行（示例数据，未写飞书）。")
        return 0

    if not (base_token and table_id):
        print("缺少飞书 base_token/table_id，先运行 setup_base.py 建表。")
        return 1

    stats["written"] = write_rows(base_token, table_id, todo)
    print(json.dumps({"written": stats["written"], "todo": len(todo),
                      "duplicates": stats["duplicates"], "stats": stats}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
