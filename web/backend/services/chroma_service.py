# web/backend/services/chroma_service.py
"""
ChromaDB 服务模块
提供向量数据库的读写操作
"""
import json
import logging
from pathlib import Path
import chromadb
from config import config
from utils.helpers import (
    to_plain_text,
    make_chroma_id,
    build_embedding_text,
    build_metadata
)
from services.ollama_service import ollama_embed

logger = logging.getLogger(__name__)


def get_collection():
    """
    获取 Chroma collection
    
    Returns:
        chromadb.Collection: Chroma 集合对象，如果不存在则返回 None
    """
    client = chromadb.PersistentClient(path=config.CHROMA_DIR)
    
    collections = client.list_collections()
    collection_names = [c.name for c in collections]
    
    if config.COLLECTION_NAME not in collection_names:
        return None
    
    return client.get_collection(config.COLLECTION_NAME)


def retrieve(question, top_k=None):
    """
    从 Chroma 检索相关文档
    
    Args:
        question: 用户问题
        top_k: 检索数量，默认为配置的 TOP_K
        
    Returns:
        dict: 检索结果，包含 documents、metadatas、distances
    """
    if top_k is None:
        top_k = config.TOP_K
    
    collection = get_collection()
    
    if collection is None:
        return None
    
    if collection.count() == 0:
        return None
    
    query_embedding = ollama_embed(question)
    
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )
    
    return results


def build_vector_database(rebuild=False):
    """
    构建向量数据库
    
    Args:
        rebuild: 是否重建（删除旧数据）
        
    Returns:
        dict: 构建结果统计信息
        
    Raises:
        FileNotFoundError: 当 JSONL 文件不存在时
        RuntimeError: 当没有可写入的 chunk 时
    """
    if not config.JSONL_PATH.exists():
        raise FileNotFoundError(f"找不到文件: {config.JSONL_PATH}")
    
    logger.info(f"读取 JSONL: {config.JSONL_PATH}")
    
    ids = []
    documents = []
    metadatas = []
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
            
            chroma_id = make_chroma_id(row, idx)
            embedding_text = build_embedding_text(row)
            metadata = build_metadata(row, idx)
            
            ids.append(chroma_id)
            documents.append(embedding_text)
            metadatas.append(metadata)
    
    logger.info(f"跳过空文本 chunks: {skipped_empty}")
    logger.info(f"跳过过短 chunks: {skipped_short}")
    logger.info(f"准备写入 Chroma 的 chunks 数量: {len(documents)}")
    
    if len(documents) == 0:
        raise RuntimeError("没有可写入的 chunk，请检查 text 字段。")
    
    client = chromadb.PersistentClient(path=config.CHROMA_DIR)
    
    if rebuild:
        try:
            client.delete_collection(config.COLLECTION_NAME)
            logger.info(f"已删除旧 collection: {config.COLLECTION_NAME}")
        except Exception:
            logger.info("没有旧 collection，直接创建。")
    
    collection = client.get_or_create_collection(
        name=config.COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
        embedding_function=None,
    )
    
    # 分批处理
    batch_size = config.BATCH_SIZE
    total_batches = (len(documents) + batch_size - 1) // batch_size
    
    for start in range(0, len(documents), batch_size):
        end = min(start + batch_size, len(documents))
        
        batch_ids = ids[start:end]
        batch_docs = documents[start:end]
        batch_metas = metadatas[start:end]
        
        embeddings = ollama_embed(batch_docs)
        
        collection.upsert(
            ids=batch_ids,
            documents=batch_docs,
            metadatas=batch_metas,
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
    """
    检查系统各组件状态
    
    Returns:
        dict: 系统状态信息
    """
    status = {
        "ollama": False,
        "chroma": False,
        "collection_exists": False,
        "collection_count": 0,
        "jsonl_exists": config.JSONL_PATH.exists(),
    }
    
    # 检查 Ollama
    try:
        response = requests.get(f"{config.OLLAMA_BASE_URL}/api/tags", timeout=5)
        if response.status_code == 200:
            status["ollama"] = True
    except:
        pass
    
    # 检查 Chroma
    try:
        client = chromadb.PersistentClient(path=config.CHROMA_DIR)
        status["chroma"] = True
        
        collections = client.list_collections()
        collection_names = [c.name for c in collections]
        
        if config.COLLECTION_NAME in collection_names:
            status["collection_exists"] = True
            collection = client.get_collection(config.COLLECTION_NAME)
            status["collection_count"] = collection.count()
    except:
        pass
    
    return status


# 导入 requests（在 check_system_status 中使用）
import requests