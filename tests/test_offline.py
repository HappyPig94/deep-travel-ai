"""v1.0 离线回归测试：不联网、不打模型，只测能算出来的东西。

跑法：.\\.venv\\Scripts\\python.exe -m pytest -q
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scoring import score_rules
from summarizer import to_text
from tools import SPLIT, estimate_budget
from user_profile import build_system


def test_split_sums_to_one():
    assert round(sum(SPLIT.values()), 6) == 1.0


def test_budget_detail_matches_total():
    r = estimate_budget(4, 3, "常规")
    assert r["总价"] == 4 * 3 * 380
    assert sum(r["分项"].values()) == r["总价"]


def test_budget_range_is_10_percent():
    r = estimate_budget(4, 3, "常规")
    low, high = r["总价区间"].split("~")
    assert int(low) < r["总价"] < int(high)


def test_budget_rejects_bad_args():
    assert "error" in estimate_budget(0, 3, "常规")
    assert "error" in estimate_budget(2, 3, "奢华")


def test_rule_score_synonym():
    miss, sc = score_rules("走平路，吃免辣的菜", ["老人", "不辣|忌辣|免辣"])
    assert sc == 0.5 and miss == ["老人"]


def test_rule_score_empty_requirement():
    assert score_rules("随便", []) == ([], 1.0)


def test_to_text_filters_tool_and_none():
    msgs = [
        {"role": "user", "content": "hi"},
        {"role": "tool", "content": "{}"},
        {"role": "assistant", "content": None},
        {"role": "assistant", "content": "yo"},
    ]
    assert to_text(msgs) == "用户：hi\n导游：yo"


def test_build_system_order():
    s = build_system("BASE", {"name": "自己猜"}, "聊过成都")
    assert s.index("自己猜") < s.index("聊过成都") < s.index("BASE")


def test_clean_env_strips_non_ascii():
    from config import clean_env
    assert clean_env("abc.def\u3000") == "abc.def"        # 全角空格
    assert clean_env("\u201cabc.def\u201d") == "abc.def"  # 中文引号
    assert clean_env(" abc.def ") == "abc.def"
