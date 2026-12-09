"""配置模块：所有和"外部服务"有关的东西都放这里。

为什么单独一个文件？
- 密钥、模型名只在这里读一次，其他文件 import 就行，不会东一处西一处。
- 换模型（智谱 -> DeepSeek -> 通义）只改 .env，代码不动。
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("API_KEY", "").strip()
BASE_URL = os.getenv("BASE_URL", "https://open.bigmodel.cn/api/paas/v4").strip()
MODEL = os.getenv("MODEL", "glm-5.3-flashx").strip()


def get_client() -> OpenAI:
    """返回模型客户端。

    智谱、DeepSeek、通义、豆包都是 OpenAI 兼容协议，
    所以同一套 openai SDK 可以直连，只换 BASE_URL / MODEL。
    """
    if not API_KEY:
        raise RuntimeError(
            "没读到 API_KEY。\n"
            "请在本目录新建 .env，写入：\n"
            "API_KEY=你的密钥\n"
            "BASE_URL=https://open.bigmodel.cn/api/paas/v4\n"
            "MODEL=glm-5.3-flashx"
        )
    return OpenAI(api_key=API_KEY, base_url=BASE_URL)