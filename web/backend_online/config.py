"""
配置管理模块
包含 DeepSeek API 和本地 ChromaDB 配置参数
"""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent.parent


class Config:
    """系统配置类"""

    # DeepSeek API 配置
    DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
    DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
    GEN_MODEL = "deepseek-v4-flash"

    # 本地 Ollama 嵌入配置（用于 ChromaDB 查询/构建，必须与索引时使用同一模型）
    OLLAMA_BASE_URL = "http://localhost:11434"
    EMBED_MODEL = "bge-m3:latest"

    # Chroma 配置
    CHROMA_DIR = str(PROJECT_ROOT / "rag" / "data" / "chroma_siloxane")
    COLLECTION_NAME = "siloxane_rag_chunks_bge_m3"

    # RAG 参数
    TOP_K = 8
    MAX_CONTEXT_CHARS = 16000
    TEMPERATURE = 0.1

    # 智能回退阈值（余弦距离，越低越相关）
    # 当检索结果平均距离 > RELEVANCE_THRESHOLD 时，触发通用知识回退
    # 推荐范围：0.5（严格）~ 0.8（宽松）
    RELEVANCE_THRESHOLD = 0.45

    # 数据路径
    JSONL_PATH = PROJECT_ROOT / "rag" / "data" / "jsonl" / "rag_chunks.jsonl"

    # 批处理配置
    BATCH_SIZE = 16
    MIN_TEXT_CHARS = 20

    # Flask 配置
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "siloxane-online-secret-2024")
    HOST = '0.0.0.0'
    PORT = 5001
    DEBUG = True


config = Config()
