"""v0.8 摘要记忆：把滑出窗口的对话压成一段话，每轮拼回 system。

v1.1：摘要也按会话分开存。服务模式下是 data/summaries/<session_id>.txt，
命令行模式（不传 session_id）仍用原来的 data/summary.txt。
"""

import re
from pathlib import Path

from config import MODEL, get_client

SUMMARY_PATH = Path(__file__).parent / "data" / "summary.txt"
SUMMARY_DIR = Path(__file__).parent / "data" / "summaries"


def _summary_path(session_id: str | None = None) -> Path:
    if not session_id:
        return SUMMARY_PATH
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "_", session_id) or "default"
    return SUMMARY_DIR / f"{cleaned}.txt"

PROMPT = """你在压缩一段旅行咨询的对话记录，供后续参考。

要求：
1. 只保留事实和结论：去过/想去哪、几个人、几天、定了什么、用户的偏好和禁忌（吃辣、不能爬山、带老人等）、还没解决的问题。
2. 不要寒暄、不要评价、不要"用户询问了…"这种废话。
3. 总长不超过 120 字，用分句连写，不要分行。

已有摘要（可能为空）：
{old}

本次需要合并的新对话：
{dialogue}

输出合并后的新摘要，只输出摘要正文。"""


def to_text(msgs: list[dict]) -> str:
    lines = []
    for m in msgs:
        if m["role"] not in ("user", "assistant"):
            continue
        if not m.get("content"):
            continue
        who = "用户" if m["role"] == "user" else "导游"
        lines.append(f"{who}：{m['content']}")
    return "\n".join(lines)


def summarize(dropped: list[dict], old: str = "") -> str:
    dialogue = to_text(dropped)
    if not dialogue:
        return old
    resp = get_client().chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": PROMPT.format(old=old or "（无）", dialogue=dialogue)}],
        temperature=0.2,
    )
    return resp.choices[0].message.content.strip()


def load_summary(session_id: str | None = None) -> str:
    try:
        return _summary_path(session_id).read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return ""


def save_summary(text: str, session_id: str | None = None) -> None:
    path = _summary_path(session_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
