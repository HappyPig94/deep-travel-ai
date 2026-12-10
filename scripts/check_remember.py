"""v0.7 验收：模型自己调 remember 写档，换新会话也能读出来。"""

import json
from pathlib import Path

from agent import run
from persona import SYSTEM_PROMPT

P = Path(__file__).parent / "data" / "profile.json"


def new_session():
    return [{"role": "system", "content": SYSTEM_PROMPT}]


# 1. 清空档案，模拟第一次见面的用户
P.write_text("{}", encoding="utf-8")

# 2. 第一段对话：只说不问，看它会不会自己调 remember
h1 = new_session()
print(">>> 第一段：", run("我叫老王，两个人，准备去重庆，玩三天", h1))
print("--- 落盘内容 ---")
print(P.read_text(encoding="utf-8"))

# 3. 全新会话，历史里没有任何上下文
print("\n>>> 新会话：", run("我叫什么？几个人？去哪？玩几天？", new_session()))
