#!/usr/bin/env python3
"""benchmark-monitor 公共工具：配置读取、密钥脱敏、命令调用。

规则：
- 不在任何脚本里硬编码密钥；密钥只从 config.json 或环境变量读取。
- 对话/日志/回复里只输出脱敏后的占位符，不打印明文。
"""
import json
import os
import subprocess
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = SKILL_ROOT / "config.json"
EXAMPLE_PATH = SKILL_ROOT / "config.example.json"


def mask(value: str) -> str:
    if not value:
        return "(空)"
    v = str(value)
    if len(v) <= 4:
        return "****"
    return f"****{v[-4:]}"


def load_config(config_path: str = "") -> dict:
    """读取配置：config.json > 环境变量覆盖；getnote 缺省时回退 ~/.getnote/config.json。"""
    path = Path(config_path) if config_path else CONFIG_PATH
    cfg = {}
    if path.exists():
        cfg = json.loads(path.read_text(encoding="utf-8"))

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

    # getnote 回退到本机 CLI 配置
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
    return cfg


def save_config(cfg: dict, config_path: str = "") -> Path:
    path = Path(config_path) if config_path else CONFIG_PATH
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        path.chmod(0o600)
    except Exception:
        pass
    return path


def run_cli(argv: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout)


def lark(argv_extra: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
    return run_cli(["lark-cli", "base"] + argv_extra + ["--as", "user"], timeout=timeout)


def parse_json_out(text: str):
    try:
        return json.loads(text)
    except Exception:
        return None
