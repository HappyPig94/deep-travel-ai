"""v0.4 工具层：三个纯函数，只做确定性计算，不调用大模型。

纯函数的三条硬约束（接 function calling 之前必须守住）：
1. 不依赖 self、不读写全局可变状态，输入全部从参数进来；
2. 函数内部不 print，结果一律 return，谁打印由调用方决定；
3. 不修改读进来的数据（SPOTS 里的 dict 只读不改）。
"""

import json                     # 读 spots.json 用
from pathlib import Path        # 用 Path 拼路径，避开 Windows 反斜杠转义问题

BASE_DIR = Path(__file__).resolve().parent      # tools.py 所在目录，后面的路径都相对它
DATA_PATH = BASE_DIR / "data" / "spots.json"    # 景点数据文件路径

# 模块级只读一次盘：函数被调用再多次也不重复 IO
SPOTS: list[dict] = json.loads(DATA_PATH.read_text(encoding="utf-8"))

# 档位 -> 每日人均花费（元，含住宿、吃饭、门票、市内交通四项）
PRICE_PER_DAY = {"穷游": 180, "常规": 380, "舒适": 800}


def get_spot_detail(name: str) -> dict | None:
    """按景点名查完整信息：命中返回该景点 dict，查不到返回 None。"""
    for s in SPOTS:                 # 逐条比对 SPOTS
        if s["name"] == name:       # 名字完全相等才算命中
            return s                # 命中立刻返回整个 dict，函数到此结束
    return None                     # 缩进在 for 外面：循环全走完还没命中，才算查不到


def list_spots(city: str | None = None, type: str | None = None) -> list[str]:
    """按城市/类型筛选景点名；两个都不传就返回全部景点名。

    参数 type 和内置函数 type 重名，这里是有意的：它会作为字段名暴露给
    大模型，叫 type 比叫 spot_type 更贴近模型的表述习惯。
    """
    result: list[str] = []                          # 结果容器，先空着
    for s in SPOTS:                                 # 逐条过筛
        if city is not None and s["city"] != city:  # 传了城市但对不上 -> 跳过
            continue                                # 用 is not None，别写 if city，空字符串会误判
        if type is not None and s["type"] != type:  # 传了类型但对不上 -> 跳过
            continue
        result.append(s["name"])                    # 两道门都过，只收名字，不收整个 dict
    return result                                   # 筛不到返回空列表，空列表不算错误


SPLIT = {'住宿': 0.45, '餐饮': 0.30, '门票交通': 0.25}   # 分项比例，三项之和必须等于 1.0


def estimate_budget(days: int, people: int, level: str) -> dict:
    """估算总花费：总价 = 天数 × 人数 × 每日人均。参数非法时返回 {"error": ...}。"""
    if days <= 0 or people <= 0:                    # 校验必须在最前面，写在 return 后面就是死代码
        return {"error": "天数和人数必须大于0"}
    if level not in PRICE_PER_DAY:                  # 档位写错不能让程序崩在 KeyError 上
        levels = "/".join(PRICE_PER_DAY)            # 拼合法档位，方便模型自我纠正
        return {"error": f"档位只能是 {levels}"}

    daily = PRICE_PER_DAY[level]                    # 查表拿每日人均，不需要推导式
    total = days * people * daily                   # 算总价：模型只负责转述，不负责算

    detail = {}
    for k, p in SPLIT.items():
        if k == "门票交通":                          # 最后一项吸收四舍五入误差，保证三项之和 = 总价
            detail[k] = total - sum(detail.values())
        else:
            detail[k] = round(days * people * daily * p)

    low, high = round(total * 0.9), round(total * 1.1)   # ±10% 当区间，估算本来就该有浮动

    return {                                        # 返回结构化结果，键名固定
        "总价": total,
        "总价区间": f"{low}~{high}",
        "分项": detail,                              # 模型只有拿到分项，才拆得出来
        "每日人均": daily,
        "档位": level,
        "天数": days,
        "人数": people,
    }


if __name__ == "__main__":                          # 自测块：只有直接运行本文件才执行
    print(get_spot_detail("武侯祠"))                # 命中：打印一条完整 dict
    print(get_spot_detail("外滩"))                  # 未命中：打印 None
    print(list_spots(city="南昌"))                  # 单条件筛选
    print(list_spots(city="成都", type="美食"))     # 双条件筛选
    print(list_spots())                             # 不传参：返回全部景点名
    print(estimate_budget(3, 2, "常规"))            # 正常：3 天 2 人常规 = 2280
    print(estimate_budget(0, 2, "常规"))            # 边界：返回 error
    print(estimate_budget(3, 2, "奢华"))            # 非法档位：返回 error


