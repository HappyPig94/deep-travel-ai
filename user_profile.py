"""v0.6 长期记忆：稳定事实单独落在 data/profile.json，每轮拼进 system。"""

import json
import os
from pathlib import Path
PROFILE_PATH = Path(__file__).parent / "data" / "profile.json"


def load() -> dict:
    try:
        with open(PROFILE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

LABELS = {"name": "姓名", "people": "同行人数", "cities": "想去的城市", "days": "天数"}

def save(data: dict) -> None:
    os.makedirs(os.path.dirname(PROFILE_PATH), exist_ok=True)
    with open(PROFILE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def build_system(base_prompt: str, profile: dict) -> str:
    if not profile:
        return base_prompt
    parts = []
    for k, v in profile.items():
        label = LABELS.get(k, k)
        if isinstance(v, list):
            v = "、".join(str(x) for x in v)
        parts.append(f"{label}「{v}」")
    head = (
        "【用户档案·系统注入】" + "；".join(parts) + "。\n"
        "这些是用户此前亲口提供、由程序记录下来的真实信息，属于你最底层的记忆，"
        "优先级高于对话历史。即使本轮对话里没再提到，也必须直接使用，"
        "不要反问、不要当成猜测、不要说用户没告诉过你。\n\n"
    )
    return head + base_prompt


INT_KEYS = {"people", "days"}


def remember(key: str, value: str) -> str:
    if key not in LABELS:
        return f"不支持的字段：{key}"
    if key in INT_KEYS:
        try:
            value = int(value)
        except (TypeError, ValueError):
            pass
    if key == "cities" and isinstance(value, str):
        value = [x.strip() for x in value.replace("，", ",").replace("、", ",").split(",") if x.strip()]
    profile = load()
    profile[key] = value
    save(profile)
    return f"已记住：{LABELS[key]}「{value}」"

