"""v0.5 网页界面：把 agent.run() 包成 Streamlit 聊天窗。

三条铁律（写错就跑不通）：
1. 历史必须放 st.session_state，脚本每轮重跑，普通变量会清零。
2. 渲染时跳过 role="tool" 和 content=None 的条目，否则 chat_message 报错。
3. 不要在调 run() 前手动 append 用户消息，run() 内部已经 append 了。
"""

import os
import sys

import streamlit as st

# 云端容器的 stdout 编码不一定是 UTF-8，print 中文会抛 UnicodeEncodeError。
# 这里强制改掉，比在每个 print 外面套 try 干净。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 部署到 Streamlit Cloud 时密钥配在 Secrets（TOML），本地跑则用 .env。
# 必须在 import config 之前塞进环境变量——config 是 import 那一刻读的。
try:
    for _k in ("API_KEY", "BASE_URL", "MODEL"):
        if _k in st.secrets and not os.getenv(_k):
            os.environ[_k] = str(st.secrets[_k])
except Exception:
    pass          # 本地没有 secrets.toml，忽略

from persona import SYSTEM_PROMPT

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

# 2.5 开场白占一个固定槽位（st.empty 让 DOM 位置恒定，否则 React 报 insertBefore）
hint = st.empty()
if len(st.session_state.history) == 1:
    hint.markdown("👋 你好，我是深度游 AI。告诉我城市、人数、天数，我来排路线、查景点、算预算。")

# 3. 收输入
prompt = st.chat_input("比如：南昌，两个人，两天，想吃辣")

if prompt:
    with st.chat_message("user"):
        st.write(prompt)

    from agent import run            # 懒加载：避免启动时就把 agent→rag→chromadb 整条链拉起来

    with st.spinner("想一想…"):
        run(prompt, st.session_state.history)   # 结果已经进 history，不用接返回值

    # 算完立刻重跑：每轮都纯粹按 history 从头画，元素结构永远一致
    st.rerun()

# 4. 侧边栏调试：看历史条数，验证 +4 规律
with st.sidebar:
    from summarizer import load_summary
    st.write(f"历史条数：{len(st.session_state.history)}")
    st.write(f"摘要：{load_summary() or '（空）'}")

    if st.button("清空对话"):
        st.session_state.history = [{"role": "system", "content": SYSTEM_PROMPT}]
        st.rerun()