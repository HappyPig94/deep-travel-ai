"""v1.0 上下文裁剪：纯函数，不联网、不要密钥，能离线测。

为什么要单独一个文件：
v0.2 起 trim 一直写在 agent.py 里，而 agent.py 一 import 就要建模型客户端（要密钥）、
还要加载 chromadb，结果这条最该被测试的逻辑，在没有密钥的环境（比如 CI）里跑不起来。
纯逻辑从"会连外部"的模块里拆出来，是项目能不能自动化测试的分水岭。
"""


def trim(messages: list[dict], keep_rounds: int = 3) -> list[dict]:
    """只保留最近 keep_rounds 轮，返回被删掉的那一段（给摘要用）。"""
    user_index = [i for i, m in enumerate(messages) if m["role"] == "user"]
    if len(user_index) <= keep_rounds:
        return []
    start = user_index[-keep_rounds]
    dropped = messages[1:start]
    del messages[1:start]
    return dropped
