"""v0.8 摘要记忆：把滑出窗口的对话压成一段话，每轮拼回 system。"""

from pathlib import Path

from config import MODEL, get_client

SUMMARY_PATH = Path(__file__).parent / "data" / "summary.txt"
_client = get_client()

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
    resp = _client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": PROMPT.format(old=old or "（无）", dialogue=dialogue)}],
        temperature=0.2,
    )
    return resp.choices[0].message.content.strip()


def load_summary() -> str:
    try:
        return SUMMARY_PATH.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return ""


def save_summary(text: str) -> None:
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.write_text(text, encoding="utf-8")
