"""v0.4 第二步：把 tools.py 的三个函数交给模型，让它自己决定调哪个。"""

import json
import os

from persona import SYSTEM_PROMPT
from config import MODEL, get_client
from rag import MAX_DISTANCE, search
from tools import get_spot_detail, list_spots, estimate_budget
from user_profile import load, build_system, remember
from summarizer import load_summary, save_summary, summarize
from context import trim
client = get_client()    # 模块级，只建一次
STATS = {"calls": 0, "prompt": 0, "completion": 0, "total": 0}


def count_usage(resp) -> None:
    """把一次请求的 token 记进账本。usage 可能为空，要兜住。"""
    u = getattr(resp, "usage", None)
    if not u:
        return
    STATS["calls"] += 1
    STATS["prompt"] += u.prompt_tokens or 0
    STATS["completion"] += u.completion_tokens or 0
    STATS["total"] += u.total_tokens or 0

# v0.9 消融开关：改环境变量即可对比，不动代码
KEEP_ROUNDS = int(os.getenv("KEEP_ROUNDS", "3"))
USE_SUMMARY = os.getenv("USE_SUMMARY", "1") != "0"

TOOLS = [

    {
        "type": "function",
        "function": {
            "name": "get_spot_detail",
            "description": "查询某个景点的开放时间、门票价格和玩法提示。用户问到具体景点的信息时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "景点名称，例如 武侯祠"}
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_spots",
            "description": "按城市或类型列出景点名称。用户问某地有哪些景点、有什么美食/自然/人文景点时调用。两个条件都不传则返回全部景点。",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "城市名，只支持 成都、重庆、南昌",
                        "enum": ["成都", "重庆", "南昌"],
                    },
                    "type": {
                        "type": "string",
                        "description": "景点类型，只支持 人文、美食、自然",
                        "enum": ["人文", "美食", "自然"],
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "estimate_budget",
            "description": "按天数、人数和消费档位估算旅行花费（单位：元）。用户问要花多少钱、预算够不够时调用。返回总价、总价区间（±10%）和住宿/餐饮/门票交通三项分项，分项之和等于总价。回答时必须给出总价区间，并把三项分项分别列出。",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {"type": "integer", "description": "旅行天数，正整数"},
                    "people": {"type": "integer", "description": "人数，正整数"},
                    "level": {
                        "type": "string",
                        "description": "消费档位，穷游最省、舒适最好",
                        "enum": ["穷游", "常规", "舒适"],
                    },
                },
                "required": ["days", "people", "level"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_spots",
            "description": "在景点资料库里做语义检索，查开放时间、玩法提示、注意事项这类细节。用户问某地有什么好吃好玩、某类地方什么时候去人少、某个景点怎么玩时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "检索用的自然语言问题，例如 成都早上人少的地方",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "remember",
            "description": "当用户主动说出自己的姓名、同行人数、想去的城市、游玩天数这类稳定信息时调用，把信息保存下来。临时性问题（今天天气、某景点几点开门）不要调用。同名信息再次出现时直接覆盖。",
            "parameters": {
                "type": "object",
                "properties": {
                    "key": {
                        "type": "string",
                        "description": "要记的字段",
                        "enum": ["name", "people", "cities", "days"],
                    },
                    "value": {
                        "type": "string",
                        "description": "字段的值。数字请用阿拉伯数字，例如 自己猜、2、重庆、3",
                    },
                },
                "required": ["key", "value"],
            },
        },
    },

]
def search_spots(query:str) ->str:
    hits=search(query,k=3)
    if not hits or hits[0][2]>MAX_DISTANCE:
        return "景点库里没用相关资料"
    return "\n".join(doc for name, doc, dist in hits)

# 模型给的是字符串函数名，执行要真函数，这张表就是桥

TOOL_MAP = {
    "get_spot_detail": get_spot_detail,
    "list_spots": list_spots,
    "estimate_budget": estimate_budget,
    "search_spots":search_spots,
    "remember": remember,
}

def run(user_input: str, messages: list[dict], session_id: str | None = None) -> str:
    """跑一轮问答。

    session_id 是 v1.1 加的：服务模式下由接口传进来，
    用来给每个用户分开存 profile / summary，避免串号。
    命令行和 ui.py 不传，走原来的全局文件，行为不变。
    """
    messages.append({"role": "user", "content": user_input})      # 1. 用户这句话进历史
    dropped = trim(messages, KEEP_ROUNDS)  # 1. 收到被删的部分
    if dropped and USE_SUMMARY:  # 2. 有东西被删、且没关摘要才摘要
        old = load_summary(session_id)
        save_summary(summarize(dropped, old), session_id)  # 3. 合并后落盘

    messages[0]["content"] = build_system(
        SYSTEM_PROMPT, load(session_id), load_summary(session_id) if USE_SUMMARY else ""
    )  # 4. 拼进 system

    resp = client.chat.completions.create(                        # 2. 第一次请求，带上工具清单
        model=MODEL,                                              #    别写 stream=True
        messages=messages,
        tools=TOOLS,
    )
    count_usage(resp)
    msg = resp.choices[0].message                                 # 3. 取出这一轮的回复对象

    if not msg.tool_calls:                                        # 4. 没要工具：它已经在直接回答
        messages.append({"role": "assistant", "content": msg.content})
        return msg.content                                        #    提前返回，后面一行都不执行

    messages.append(msg.model_dump())                             # 5. 要工具了：转纯 dict 再放回历史

    for tc in msg.tool_calls:                                     # 6. 可能一次要调好几个，逐个处理
        name = tc.function.name                                   # 6.1 函数名，字符串
        args = json.loads(tc.function.arguments or "{}")           # 6.2 参数字符串转 dict，空串兜 {}
        # remember 要绑定 session_id：模型只给 key/value，不知道"这是谁的历史"
        if name == "remember" and session_id:
            result = remember(session_id=session_id, **args)
        else:
            result = TOOL_MAP[name](**args)                        # 6.3 查表拿真函数，** 把 dict 拆成关键字参数
        messages.append({                                          # 6.4 结果回填，role 必须是 tool
            "role": "tool",
            "tool_call_id": tc.id,                                 #      和这次调用配对，写错直接 400
            "content": json.dumps(result, ensure_ascii=False),      #      dict 必须转成字符串
        })

    resp2 = client.chat.completions.create(                        # 7. 再请求一次，让它把工具结果说成人话
        model=MODEL,
        messages=messages,
    )
    count_usage(resp2)
    final = resp2.choices[0].message.content                      # 8. 这次一定没有 tool_calls，直接是文本
    messages.append({"role": "assistant", "content": final})
    return final

if __name__ == "__main__":
    # 五轮自测：覆盖 工具调用 / RAG 检索 / 预算计算 / 裁剪后还记得多少
    history = [{"role": "system", "content": SYSTEM_PROMPT}]

    questions = [
        "我叫自己猜，准备去成都，一共五个人",
        "武侯祠几点关门",
        "成都早上人少的地方有哪些",
        "五个人去四天，想舒服点要多少钱",
        "还记得我叫什么、几个人、去哪吗",
    ]

    for i, q in enumerate(questions, 1):
        print(f"\n>>> 第{i}轮: {q}")
        print(run(q, history))
        print(f"--- 历史条数: {len(history)}")     # 期望 3 → 7 → 11 → 13 → 11，触顶后回落





