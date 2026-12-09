"""
一次性诊断脚本：标定检索距离阈值，用途见面试题库第 23 题。跑完可删。
"""

from rag import search

related = ["成都早上人少", "重庆哪里看夜景", "南昌吃什么"]
unrelated = ["成都到拉萨多远", "怎么申请护照", "推荐个显卡"]

for label, qs in [("相关问题", related), ("无关问题", unrelated)]:
    print(f"\n--- {label} ---")
    for q in qs:
        name, doc, dist = search(q, k=1)[0]
        print(f"{q}  →  {name}   距离 {dist:.4f}")
