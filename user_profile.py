"""v0.6 长期记忆：稳定事实单独落在 data/profile.json，每轮拼进 system。"""

import json
import os
import re
from pathlib import Path

# v1.1 多用户隔离：不再人人共用一个 profile.json
# 单机/命令行模式（没传 session_id）还是用原来的全局文件，保持向后兼容；
# 服务模式（传了 session_id）每人一个文件：data/profiles/<session_id>.json
PROFILE_PATH = Path(__file__).parent / "data" / "profile.json"
PROFILE_DIR = Path(__file__).parent / "data" / "profiles"


def _safe(session_id: str) -> str:
    """清洗 session_id，防止有人传 ../ 之类的路径穿越。"""
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "_", session_id)
    return cleaned or "default"


def _profile_path(session_id: str | None = None) -> Path:
    if not session_id:
        return PROFILE_PATH
    return PROFILE_DIR / f"{_safe(session_id)}.json"


def load(session_id: str | None = None) -> dict:
    try:
        with open(_profile_path(session_id), "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

LABELS = {"name": "姓名", "people": "同行人数", "cities": "想去的城市", "days": "天数"}

def save(data: dict, session_id: str | None = None) -> None:
    path = _profile_path(session_id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def build_system(base_prompt: str, profile: dict, summary: str = "") -> str:
    if not profile and not summary:
        return base_prompt
    parts = []
    for k, v in profile.items():
        label = LABELS.get(k, k)
        if isinstance(v, list):
            v = "、".join(str(x) for x in v)
        parts.append(f"{label}「{v}」")

    head = ""
    if parts:
        head += "【用户档案·系统注入】" + "；".join(parts) + "。\n"
    if summary:
        head += f"【此前对话摘要】{summary}\n"
    head += (
        "以上是用户此前提供、由程序记录的真实信息，优先级高于对话历史。"
        "即使本轮没提到，也必须直接使用，不要反问、不要当成猜测。\n\n"
    )
    return head + base_prompt



INT_KEYS = {"people", "days"}


def remember(key: str, value: str, session_id: str | None = None) -> str:
    if key not in LABELS:
        return f"不支持的字段：{key}"
    if key in INT_KEYS:
        try:
            value = int(value)
        except (TypeError, ValueError):
            pass
    if key == "cities" and isinstance(value, str):
        value = [x.strip() for x in value.replace("，", ",").replace("、", ",").split(",") if x.strip()]
    profile = load(session_id)
    profile[key] = value
    save(profile, session_id)
    return f"已记住：{LABELS[key]}「{value}」"

