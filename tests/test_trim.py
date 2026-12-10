"""trim 的回归测试：现在不依赖密钥、不加载向量库，毫秒级跑完。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from context import trim


def _history(rounds: int) -> list[dict]:
    msgs = [{"role": "system", "content": "s"}]
    for i in range(rounds):
        msgs += [{"role": "user", "content": f"u{i}"}, {"role": "assistant", "content": f"a{i}"}]
    return msgs


def test_trim_keeps_last_three_rounds():
    msgs = _history(5)
    dropped = trim(msgs, keep_rounds=3)
    assert len(msgs) == 1 + 6            # 只留最近 3 轮
    assert len(dropped) == 4             # 被删的两轮交出来了
    assert dropped[0]["content"] == "u0"


def test_trim_does_nothing_when_short():
    msgs = _history(3)
    assert trim(msgs, keep_rounds=3) == []
    assert len(msgs) == 7


def test_trim_respects_custom_rounds():
    msgs = _history(4)
    trim(msgs, keep_rounds=1)
    assert len(msgs) == 3                # system + 最后一轮
