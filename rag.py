"""v0.3 RAG：把景点数据变成可检索的知识库。

设计说明：
- 用智谱 embedding-3 做向量化（2048 维，中文效果好），不用 Chroma 自带的英文模型。
- 库文件存在 data/chroma，持久化，重启不丢。
- build() 只在库为空时入库，避免每次启动重复写入。
"""

import json
from pathlib import Path
from venv import create

import chromadb
from chromadb import Documents, EmbeddingFunction, Embeddings
from httpx2 import query
from openai import OpenAI, embeddings

from config import API_KEY, BASE_URL
MAX_DISTANCE = 1.25
BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "spots.json"
DB_PATH = BASE_DIR / "data" / "chroma"

_client = OpenAI(api_key=API_KEY, base_url=BASE_URL)


class ZhipuEmbedding(EmbeddingFunction):
    """把 Chroma 的嵌入接口接到智谱 embedding-3 上。
    Chroma 要求嵌入函数是「收一批文本、返回一批向量」的可调用对象，
    顺序必须一一对应，否则检索会张冠李戴。
    """
    def __init__(self) -> None:
        pass

    def __call__(self, input: Documents) -> Embeddings:
        resp = _client.embeddings.create(model="embedding-3", input=list(input))
        return [d.embedding for d in resp.data]


def to_document(spot: dict) -> str:
    """把一条景点记录拼成一段适合被检索的文本。"""
    return f"{spot["name"]}属于{spot["city"]}类型是{spot["type"]}时间:{spot["hours"]}价格,{spot["price"]}。本地人提示:{spot["tips"]}"

def build() -> None:
    """建库：库为空才入库。"""
    client = chromadb.PersistentClient(path=str(DB_PATH))
    collection = client.get_or_create_collection(
        name="spots",
        embedding_function=ZhipuEmbedding(),
    )
    if collection.count() > 0:
        print(f"已经有 {collection.count()} 条，跳过入库")
        return

    spots = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    documents = [to_document(s) for s in spots]
    metadatas = [{"name": s["name"], "city": s["city"], "type": s["type"]} for s in spots]
    ids = [s["name"] for s in spots]

    collection.add(documents=documents, metadatas=metadatas, ids=ids)
    print(f"入库完成，共 {len(documents)} 条")


def search(query: str, k: int = 3):
    """检索：返回 [(景点名, 距离), ...]。"""
    client = chromadb.PersistentClient(path=str(DB_PATH))
    collection = client.get_or_create_collection(
        name="spots",
        embedding_function=ZhipuEmbedding(),
    )
    res = collection.query(query_texts=[query], n_results=k)
    docs = res["documents"][0]
    names=[m["name"]for m in res["metadatas"][0]]
    distances=res["distances"][0]
    return list(zip(names,docs,distances))


if __name__ == "__main__":
    build()
    for q in ["早上人少的地方", "想吃小吃", "爬山的"]:
        print(f"\n=== {q} ===")
        for name, doc,dist in search(q):
            print(f"  {name}   距离 {dist:.4f}")