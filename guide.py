"""对话核心：v0.1 只做三件事——装人设、记住本轮对话、流式输出。

刻意不做的事（留给后面版本，别提前上复杂度）：
- 不做向量库检索（v0.3 RAG）
- 不做工具调用（v0.4 function calling）
- 不做预算/行程校验（后面做 Agent 时才有必要）
"""

from typing import Generator


from config import MODEL, get_client
from persona import SYSTEM_PROMPT
from rag import search,MAX_DISTANCE

class ChatGuide:
    """一个导游会话。

    messages 就是 OpenAI 协议里的对话历史：
        [{"role": "system", ...}, {"role": "user", ...}, {"role": "assistant", ...}]
    模型本身没有记忆，所谓"多轮对话"就是把历史重新发一遍。
    """

    def __init__(self, system_prompt: str = SYSTEM_PROMPT, model: str = MODEL):
        self.client = get_client()
        self.model = model
        self.messages: list[dict] = [{"role": "system", "content": system_prompt}]
        self.usage = {"prompt": 0, "completion": 0, "total": 0}

    def stream_reply(self, user_input: str) -> Generator[str, None, None]:
        """发一句话，逐字吐回模型的回答。

        yield 而不是 return：调用方可以边收边打印，用户不用干等 5 秒。
        """
        self.messages.append({"role": "user", "content": user_input})
        self.trim_history()

        hits = search(user_input, k=3)
        if not hits or hits[0][2] > MAX_DISTANCE:
            answer = "我的景点库里没有这方面的资料。你可以问我成都、重庆、南昌的景点、门票、开放时间或本地玩法。"
            self.messages.append({"role": "assistant", "content": answer})
            yield answer
            return
        context = "\n".join(doc for name, doc, dist in hits)
        augmented = (
            f"{user_input}\n\n"
            f"【参考资料】\n{context}\n"
            f"【回答规则】\n"
            f"1. 只能依据上面的参考资料回答，不要用你自己的知识补充事实、数字、距离、路线。\n"
            f"2. 如果参考资料不足以回答，直接说“我的景点库里没有这方面的资料”，并说明你能回答哪些方向。"
        )
        payload = self.messages[:-1] + [{"role": "user", "content": augmented}]

        stream = self.client.chat.completions.create(
            model=self.model,
            messages=payload,
            temperature=0.7,
            stream=True,
            stream_options={"include_usage": True},
        )

        collected: list[str] = []
        for chunk in stream:
            if chunk.usage:  # 最后一个包才带 usage
                self._add_usage(chunk.usage)
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if delta:
                collected.append(delta)
                yield delta

        # 关键：把完整回答写回历史，否则下一轮模型不知道刚说过什么
        self.messages.append({"role": "assistant", "content": "".join(collected)})

    def reset(self) -> None:
        """清空对话，只保留人设。"""
        self.messages = self.messages[:1]
        self.usage = {"prompt": 0, "completion": 0, "total": 0}

    def trim_history(self,keep_rounds:int=3):
        if len(self.messages)<=1+keep_rounds *2:
            return
        system_msg=self.messages[0]
        recent_msg=self.messages[1:]
        user_index=[i for i,m in enumerate(recent_msg) if m["role"]=="user"]
        start=user_index[-keep_rounds]
        self.messages=[system_msg]+recent_msg[start:]

    def _add_usage(self, usage) -> None:
        self.usage["prompt"] += usage.prompt_tokens or 0
        self.usage["completion"] += usage.completion_tokens or 0
        self.usage["total"] += usage.total_tokens or 0