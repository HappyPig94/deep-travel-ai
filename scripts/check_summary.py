"""v0.8 验收：聊 8 轮，看滑出窗口的信息还在不在。"""

from pathlib import Path

from agent import run
from persona import SYSTEM_PROMPT
from summarizer import SUMMARY_PATH

P = Path(__file__).parent / "data" / "profile.json"

P.write_text("{}", encoding="utf-8")
SUMMARY_PATH.write_text("", encoding="utf-8")

history = [{"role": "system", "content": SYSTEM_PROMPT}]
questions = [
    "我们一家三口，我带了老人，走不了远路，也不吃辣",
    "想去成都，玩四天",
    "住哪儿方便点",
    "第一天想去武侯祠",
    "武侯祠门票多少",
    "第二天想找个清静的地方",
    "预算大概多少",
    "那吃的有什么推荐",
]

for i, q in enumerate(questions, 1):
    a = run(q, history)
    print(f"\n>>> 第{i}轮: {q}")
    print("  答:", a[:100].replace("\n", " "))
    print(f"  历史{len(history)}条 | 摘要{len(SUMMARY_PATH.read_text(encoding='utf-8'))}字")

print("\n=== summary.txt 最终内容 ===")
print(SUMMARY_PATH.read_text(encoding="utf-8"))

print("\n>>> 第9轮追问：我这趟有什么限制？")
print(run("我这趟有什么限制？", history))
