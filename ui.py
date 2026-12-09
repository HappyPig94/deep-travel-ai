"""v0.5 网页界面：把 agent.run() 包成 Streamlit 聊天窗。

三条铁律（写错就跑不通）：
1. 历史必须放 st.session_state，脚本每轮重跑，普通变量会清零。
2. 渲染时跳过 role="tool" 和 content=None 的条目，否则 chat_message 报错。
3. 不要在调 run() 前手动 append 用户消息，run() 内部已经 append 了。
"""

import streamlit as st

from persona import SYSTEM_PROMPT
from agent import run

st.set_page_config(page_title="深度游 AI", page_icon="🧭")
st.title("深度游 AI")
st.caption("告诉我城市、人数、天数，我来排路线、查景点、算预算。")

# 1. 历史只建一次
if "history" not in st.session_state:
    st.session_state.history = [{"role": "system", "content": SYSTEM_PROMPT}]

# 2. 把已有历史画出来（跳过 system / tool / 空内容）
for m in st.session_state.history:
    if m["role"] not in ("user", "assistant"):
        continue
    if not m.get("content"):
        continue
    with st.chat_message(m["role"]):
        st.write(m["content"])

# 2.5 空对话时给一句开场白（不进历史，纯展示）
if len(st.session_state.history) == 1:
    with st.chat_message("assistant"):
        st.write("你好，我是深度游 AI。告诉我城市、人数、天数，我来排路线、查景点、算预算。")

# 3. 收输入
prompt = st.chat_input("比如：南昌，两个人，两天，想吃辣")

if prompt:
    with st.chat_message("user"):
        st.write(prompt)

    with st.spinner("想一想…"):
        final = run(prompt, st.session_state.history)

    with st.chat_message("assistant"):
        st.write(final)

# 4. 侧边栏调试：看历史条数，验证 +4 规律
with st.sidebar:
    st.write(f"历史条数：{len(st.session_state.history)}")
    if st.button("清空对话"):
        st.session_state.history = [{"role": "system", "content": SYSTEM_PROMPT}]
        st.rerun()