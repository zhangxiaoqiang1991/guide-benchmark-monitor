#!/usr/bin/env python3
"""benchmark-monitor 公共工具：默认值预置、配置读取、密钥脱敏、断点状态、命令调用。

规则：
- 不在任何脚本里硬编码密钥；密钥只从 config.json 或环境变量读取。
- 对话/日志/回复里只输出脱敏后的占位符，不打印明文。
- 博主名单、表格字段、定时时间等默认值全部预置在 DEFAULTS，用户不改就用默认。
"""
import json
import os
import subprocess
import sys
import datetime
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = SKILL_ROOT / "config.json"
EXAMPLE_PATH = SKILL_ROOT / "config.example.json"
STATE_PATH = SKILL_ROOT / ".state.json"

# 预置默认值：config.json 缺失或字段为空时兜底，不需要用户填写。
DEFAULTS = {
    "tikhub_api_key": "",
    "getnote": {"api_key": "", "client_id": ""},
    "feishu": {"base_token": "", "table_id": ""},
    "bloggers": [
        {
            "name": "姜胡说",
            "sec_uid": "MS4wLjABAAAAxaSHyjKQyfWHKjIS1mYbpxxEQZpT8ogl_eyks2M_Twc",
            "douyin_url": "https://v.douyin.com/pK045khGTBA/",
            "follow_id": "",
            "topic_id": "",
        }
    ],
    "fetch": {"count": 30, "max_pages": 10, "transcript_workers": 3},
    "schedule": {"weekday": 4, "hour": 10, "minute": 0,
                 "label": "com.guide-benchmark-monitor.weekly"},
}


def mask(value: str) -> str:
    if not value:
        return "(空)"
    v = str(value)
    if len(v) <= 4:
        return "****"
    return f"****{v[-4:]}"


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(config_path: str = "") -> dict:
    """读取配置：DEFAULTS 预置 > config.json > 环境变量；getnote 缺省回退本机 CLI 配置。"""
    path = Path(config_path) if config_path else CONFIG_PATH
    cfg = json.loads(json.dumps(DEFAULTS))
    if path.exists():
        try:
            cfg = _deep_merge(cfg, json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            pass

    # 环境变量覆盖
    env_key = os.environ.get("TIKHUB_API_KEY", "").strip()
    if env_key:
        cfg["tikhub_api_key"] = env_key
    gn = cfg.setdefault("getnote", {})
    gn_key = os.environ.get("GETNOTE_API_KEY", "").strip()
    gn_cid = os.environ.get("GETNOTE_CLIENT_ID", "").strip()
    if gn_key:
        gn["api_key"] = gn_key
    if gn_cid:
        gn["client_id"] = gn_cid

    # getnote 回退到本机 CLI 配置（登录后自动生成，无需手填 Key）
    if not gn.get("api_key") or not gn.get("client_id"):
        local = Path.home() / ".getnote" / "config.json"
        if local.exists():
            try:
                lc = json.loads(local.read_text(encoding="utf-8"))
                if not gn.get("api_key"):
                    gn["api_key"] = lc.get("api_key", "")
                if not gn.get("client_id"):
                    gn["client_id"] = lc.get("client_id", "")
            except Exception:
                pass

    cfg.setdefault("feishu", {})
    cfg.setdefault("bloggers", [])
    cfg.setdefault("fetch", {})
    cfg.setdefault("schedule", {})
    return cfg


def save_config(cfg: dict, config_path: str = "") -> Path:
    path = Path(config_path) if config_path else CONFIG_PATH
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        path.chmod(0o600)
    except Exception:
        pass
    return path


# ---------- 断点续跑状态 ----------

def load_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"updated_at": "", "steps": {}, "result": {}}


def save_state(state: dict) -> None:
    state["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        STATE_PATH.chmod(0o600)
    except Exception:
        pass


def set_step(state: dict, name: str, status: str, detail: str = "", **meta) -> None:
    state.setdefault("steps", {})[name] = {
        "status": status,
        "detail": detail,
        "updated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        **meta,
    }
    save_state(state)


def step_ok(state: dict, name: str) -> bool:
    return (state.get("steps", {}).get(name) or {}).get("status") == "ok"


def reset_state() -> None:
    if STATE_PATH.exists():
        STATE_PATH.unlink()


def run_cli(argv: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout)


def _clean_lark_env() -> dict:
    """lark-cli 子进程环境：剥离 Doubao 会话注入的短期临时令牌与 app 标识，
    让 CLI 回退到本机存储、可自刷新的 OAuth 凭证。

    根因：Doubao 会话把短期临时 access token 放进 DOUBAO_OFFICE_*/LARKSUITE_CLI_*
    环境变量；lark-cli 优先用该临时令牌且不会为它做刷新。长跑流程（抓取+对齐耗时
    数分钟）一旦超过令牌有效期，网关返回 “temporary token expired” 纯文本，
    CLI 把它包成非 JSON 的 invalid_response（rc=5）。剥离这些变量后走本机
    OAuth 存储凭证，令牌由 CLI 自行刷新，不再受会话临时令牌有效期影响。
    """
    env = dict(os.environ)
    for k in list(env):
        if (k.startswith("DOUBAO_OFFICE") or k.startswith("LARKSUITE_CLI")
                or k.startswith("FEISHU_APP")):
            env.pop(k)
    return env


def lark(argv_extra: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["lark-cli", "base"] + argv_extra + ["--as", "user"],
        capture_output=True, text=True, timeout=timeout, env=_clean_lark_env(),
    )


def parse_json_out(text: str):
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:
        pass
    # 容忍 JSON 前混入的日志/提示行：截取首个 { 到末个 } 再解析。
    s = text.find("{")
    e = text.rfind("}")
    if s >= 0 and e > s:
        try:
            return json.loads(text[s:e + 1])
        except Exception:
            return None
    return None
