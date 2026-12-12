"""v1.1 第二阶段：会话历史从"进程内存"搬到 Redis。

为什么要搬：
1. 内存字典活不过进程重启——docker restart 一下，所有人的对话记忆全没。
2. 多副本部署时各存各的，用户切到另一个实例就"失忆"。
3. Redis 可以持久化，也能被多个服务实例共享。

key 的设计是这一步最关键的地方：
    history:{session_id}   ← 每个会话一个 key，天生按用户隔离
千万不能写成 history 一个 key 装所有人，那就是串号。

启动方式（端口、网络、密钥都在运行时给）：
    python -m uvicorn api:app --port 8000
"""

import json
import os
from pathlib import Path

import redis
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from persona import SYSTEM_PROMPT
from agent import run

BASE_DIR = Path(__file__).resolve().parent

# 连接 Redis。
# decode_responses=True：读出来直接是 str，不用每次手动 .decode()。
# 地址从环境变量取：本地默认 127.0.0.1；容器里换成服务名。
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
rdb = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_connect_timeout=3,        # 连不上 3 秒就报错，不要一直挂着
)

# 历史保留 7 天。每次写入都续期，聊得勤就不过期；长期不聊自动清掉。
HISTORY_TTL = 60 * 60 * 24 * 7

app = FastAPI(title="深度游 AI", docs_url=None)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

DOCS_HTML = """<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>深度游 AI - 接口文档</title>
  <link rel="stylesheet" href="/static/swagger-ui/swagger-ui.css">
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="/static/swagger-ui/swagger-ui-bundle.js"></script>
  <script>SwaggerUIBundle({ url: '/openapi.json', dom_id: '#swagger-ui' });</script>
</body>
</html>"""


@app.get("/docs", include_in_schema=False)
def docs():
    return HTMLResponse(DOCS_HTML)


# ---------------------------------------------------------------------------
# 会话历史：读写 Redis，不再用内存字典
# ---------------------------------------------------------------------------
def history_key(session_id: str) -> str:
    """每个会话一个 key。

    key 里必须带 session_id，这是"不串号"的根本。
    用 redis-cli 看 key 列表，一眼就能数出有几个人在聊。
    """
    return f"history:{session_id}"


def new_history() -> list[dict]:
    """新会话的第一条：system 人设。

    模型没有记忆，不发它就不知道自己是导游。
    """
    return [{"role": "system", "content": SYSTEM_PROMPT}]


def load_history(session_id: str) -> list[dict]:
    """从 Redis 取历史；没有就返回一份新的。"""
    raw = rdb.get(history_key(session_id))
    if raw is None:
        return new_history()
    # 存的是 JSON 字符串，取出来要还原成 Python 列表
    return json.loads(raw)


def save_history(session_id: str, msgs: list[dict]) -> None:
    """写回 Redis，并续期 7 天。

    ensure_ascii=False：中文按原样存，用 redis-cli 能直接看懂。
    ex=HISTORY_TTL：每次写入刷新过期时间。
    """
    rdb.set(
        history_key(session_id),
        json.dumps(msgs, ensure_ascii=False),
        ex=HISTORY_TTL,
    )


class ChatIn(BaseModel):
    """请求体：谁在问、问了什么。"""
    session_id: str
    message: str


class ChatOut(BaseModel):
    """响应体：谁、回答、当前历史条数。"""
    session_id: str
    reply: str
    history_len: int


@app.get("/health")
def health():
    """探活：进程活着 + Redis 通不通，一起查。

    只返回 ok 是不够的——进程活着但连不上 Redis，同样是坏的。
    """
    try:
        rdb.ping()
        redis_ok = True
    except Exception:
        redis_ok = False
    return {"ok": True, "redis": redis_ok}


@app.post("/chat", response_model=ChatOut)
def chat(body: ChatIn):
    """主接口：取历史 → 跑一轮 → 存回历史。"""
    if not body.message.strip():
        raise HTTPException(status_code=400, detail="message 不能为空")

    # 1. 取这个人的历史（可能在 Redis 里，也可能是全新的）
    msgs = load_history(body.session_id)

    # 2. run() 会往里追加：用户消息、工具调用记录、最终回答
    #    传 session_id，让 profile / summary 也按人分开存，不然还会串号
    reply = run(body.message, msgs, session_id=body.session_id)

    # 3. 写回 Redis。这一步才是"记忆活过进程重启"的关键
    save_history(body.session_id, msgs)

    return ChatOut(
        session_id=body.session_id,
        reply=reply,
        history_len=len(msgs),
    )


@app.delete("/session/{session_id}")
def reset(session_id: str):
    """删掉这个人的历史。

    数据在 Redis 里，DEL 一个 key 就够，不用重启服务。
    """
    rdb.delete(history_key(session_id))
    return {"reset": session_id}
