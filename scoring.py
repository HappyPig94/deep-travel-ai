"""v1.0 规则打分：纯函数，不联网、不要密钥。

抽出来的原因和 context.py 一样：这条逻辑要被 CI 反复跑，
不能因为同文件里还 import 着模型客户端、向量库就跟着变慢、变得要密钥。
"""


def score_rules(answer: str, must_have: list[str]) -> tuple[list[str], float]:
    """粗筛：must_have 里的词提到没有。返回（缺了哪些，命中率 0~1）。"""
    if not must_have:
        return [], 1.0

    hit = 0
    miss = []
    for item in must_have:
        words = [w.strip() for w in item.split("|") if w.strip()]   # 支持「不辣|忌辣」同义
        if any(w in answer for w in words):
            hit += 1
        else:
            miss.append(item)

    return miss, round(hit / len(must_have), 2)
