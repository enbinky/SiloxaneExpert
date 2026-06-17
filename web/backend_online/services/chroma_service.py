"""
ChromaDB 服务模块
提供向量数据库的读写操作（复用已建立的 Chroma 集合）
嵌入仍使用本地 Ollama 的 bge-m3，保证与索引时的一致性
"""
import json
import logging
import requests
import chromadb
from config import config
from utils.helpers import to_plain_text, make_chroma_id, build_embedding_text, build_metadata

logger = logging.getLogger(__name__)


def ollama_embed(text):
    """调用本地 Ollama 生成 embedding（复用索引时用的 bge-m3）"""
    url = f"{config.OLLAMA_BASE_URL}/api/embed"
    payload = {"model": config.EMBED_MODEL, "input": text}
    response = requests.post(url, json=payload, timeout=(30, 300))
    if response.status_code != 200:
        raise RuntimeError(f"Ollama embedding 调用失败: {response.status_code}\n{response.text}")
    return response.json()["embeddings"][0]


def get_collection():
    """获取 Chroma collection，不存在则返回 None"""
    client = chromadb.PersistentClient(path=config.CHROMA_DIR)
    collections = client.list_collections()
    if config.COLLECTION_NAME not in [c.name for c in collections]:
        return None
    return client.get_collection(config.COLLECTION_NAME)


def retrieve(question, top_k=None):
    """从 Chroma 检索相关文档"""
    if top_k is None:
        top_k = config.TOP_K
    collection = get_collection()
    if collection is None or collection.count() == 0:
        return None
    query_embedding = ollama_embed(question)
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )
    return results


def build_vector_database(rebuild=False):
    """构建/重建向量数据库（复用 Ollama bge-m3 嵌入）"""
    if not config.JSONL_PATH.exists():
        raise FileNotFoundError(f"找不到文件: {config.JSONL_PATH}")

    logger.info(f"读取 JSONL: {config.JSONL_PATH}")
    ids, documents, metadatas = [], [], []
    skipped_short = 0
    skipped_empty = 0

    with config.JSONL_PATH.open("r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            raw_text = to_plain_text(row.get("text")).strip()
            if not raw_text:
                skipped_empty += 1
                continue
            if len(raw_text) < config.MIN_TEXT_CHARS:
                skipped_short += 1
                continue
            ids.append(make_chroma_id(row, idx))
            documents.append(build_embedding_text(row))
            metadatas.append(build_metadata(row, idx))

    if len(documents) == 0:
        raise RuntimeError("没有可写入的 chunk，请检查 text 字段。")

    client = chromadb.PersistentClient(path=config.CHROMA_DIR)
    if rebuild:
        try:
            client.delete_collection(config.COLLECTION_NAME)
        except Exception:
            pass

    collection = client.get_or_create_collection(
        name=config.COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
        embedding_function=None,
    )

    batch_size = config.BATCH_SIZE
    total_batches = (len(documents) + batch_size - 1) // batch_size
    for start in range(0, len(documents), batch_size):
        end = min(start + batch_size, len(documents))
        embeddings = ollama_embed(documents[start:end])
        collection.upsert(
            ids=ids[start:end],
            documents=documents[start:end],
            metadatas=metadatas[start:end],
            embeddings=embeddings,
        )
        logger.info(f"进度: {(start // batch_size + 1)}/{total_batches}")

    return {
        "total": len(documents),
        "skipped_empty": skipped_empty,
        "skipped_short": skipped_short,
        "collection_count": collection.count(),
    }


def check_system_status():
    """检查系统各组件状态（Ollama 嵌入服务 + Chroma）"""
    status = {
        "ollama": False,
        "chroma": False,
        "collection_exists": False,
        "collection_count": 0,
        "deepseek_api": False,
        "jsonl_exists": config.JSONL_PATH.exists(),
    }

    # 检查 DeepSeek API
    try:
        api_key = config.DEEPSEEK_API_KEY
        status["deepseek_api"] = bool(api_key)
    except Exception:
        pass

    # 检查 Ollama
    try:
        resp = requests.get(f"{config.OLLAMA_BASE_URL}/api/tags", timeout=5)
        status["ollama"] = resp.status_code == 200
    except Exception:
        pass

    # 检查 Chroma
    try:
        client = chromadb.PersistentClient(path=config.CHROMA_DIR)
        status["chroma"] = True
        collections = client.list_collections()
        if config.COLLECTION_NAME in [c.name for c in collections]:
            status["collection_exists"] = True
            status["collection_count"] = client.get_collection(config.COLLECTION_NAME).count()
    except Exception:
        pass

    return status
