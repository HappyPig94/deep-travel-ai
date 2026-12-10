"""v0.9 评测：固定题库 + 自动打分。"""

import json
import time
from pathlib import Path

from config import MODEL, get_client          # ← 新加这一行
from agent import STATS, run
from persona import SYSTEM_PROMPT

EVALS = Path(__file__).parent / "data" / "evals.json"


def load_evals() -> list[dict]:
    return json.loads(EVALS.read_text(encoding="utf-8"))


def run_one(item: dict) -> dict:
    """跑一道题：干净历史 + 单独计时计费。"""
    history = [{"role": "system", "content": SYSTEM_PROMPT}]
    for k in STATS:
        STATS[k] = 0

    t0 = time.time()
    for q in item.get("setup", []):     # 铺垫轮：只为把窗口灌满，答案不参与打分
        run(q, history)
    answer = run(item["question"], history)
    seconds = round(time.time() - t0, 1)

    return {
        "id": item["id"],
        "question": item["question"],
        "answer": answer,
        "seconds": seconds,
        "tokens": STATS["total"],
    }


def score_rules(answer: str, must_have: list[str]) -> tuple[list[str], float]:
    """粗筛：must_have 里的词提到没有。返回（缺了哪些，命中率 0~1）。"""
    if not must_have:
        return [], 1.0

    hit = 0
    miss = []
    for item in must_have:
        words = [w.strip() for w in item.split("|") if w.strip()]
        if any(w in answer for w in words):
            hit += 1
        else:
            miss.append(item)

    return miss, round(hit / len(must_have), 2)


_judge_client = get_client()

JUDGE_PROMPT = """你是旅行 AI 的评测员，只负责打分，不要回答问题。

用户问题：
{question}

模型回答：
{answer}

评分标准：
{criteria}

按 0~5 打分：
5 = 完全达到标准，细节准确
3 = 大致达标，有明显遗漏
0 = 答非所问、编造事实、或明确违反标准
只输出 JSON，不要任何解释文字，格式：{{"score": 4, "reason": "一句话说明扣分原因"}}"""


def judge(question: str, answer: str, criteria: str) -> dict:
    resp = _judge_client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": JUDGE_PROMPT.format(
            question=question, answer=answer, criteria=criteria)}],
        temperature=0,
    )
    raw = resp.choices[0].message.content.strip()

    try:
        s, e = raw.index("{"), raw.rindex("}") + 1
        data = json.loads(raw[s:e])
        return {"score": int(data.get("score", 0)), "reason": str(data.get("reason", ""))}
    except Exception:
        return {"score": 0, "reason": f"裁判输出无法解析：{raw[:50]}"}


REPORT = Path(__file__).parent / "data" / "eval_report.json"


def run_all() -> list[dict]:
    """六道题全跑一遍，每题出四个数。"""
    rows = []

    for item in load_evals():
        r = run_one(item)                                    # 第 3 步：跑题
        miss, rule_score = score_rules(r["answer"], item["must_have"])   # 第 4 步：粗筛
        j = judge(item["question"], r["answer"], item["criteria"])       # 第 5 步：裁判

        r.update({
            "rule_score": rule_score,
            "miss": miss,
            "judge_score": j["score"],
            "judge_reason": j["reason"],
        })
        rows.append(r)

        print(f"{r['id']:<16} 规则{rule_score:.2f}  裁判{j['score']}分  "
              f"{r['seconds']:>5.1f}s  {r['tokens']:>6}tok")

    return rows


def main() -> None:
    rows = run_all()

    n = len(rows)
    avg_rule = round(sum(r["rule_score"] for r in rows) / n, 2)
    avg_judge = round(sum(r["judge_score"] for r in rows) / n, 2)
    total_tok = sum(r["tokens"] for r in rows)

    print("-" * 60)
    print(f"规则均分 {avg_rule} ｜ 裁判均分 {avg_judge} ｜ 总消耗 {total_tok} token")

    REPORT.write_text(
        json.dumps({"avg_rule": avg_rule, "avg_judge": avg_judge,
                    "total_tokens": total_tok, "rows": rows},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"报告已存 {REPORT.name}")


if __name__ == "__main__":
    main()


