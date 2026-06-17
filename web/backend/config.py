"""
配置管理模块
包含所有系统配置参数
"""
from pathlib import Path

# ==================== 项目路径配置 ====================
PROJECT_ROOT = Path(__file__).parent.parent.parent  # 指向项目根目录 Siloxane_IQAExpert


class Config:
    """系统配置类"""
    
    # Chroma 配置
    CHROMA_DIR = str(PROJECT_ROOT / "rag" / "data" / "chroma_siloxane")
    COLLECTION_NAME = "siloxane_rag_chunks_bge_m3"
    
    # Ollama 配置
    OLLAMA_BASE_URL = "http://localhost:11434"
    EMBED_MODEL = "bge-m3:latest"
    GEN_MODEL = "Siloxane:latest"
    
    # RAG 参数
    TOP_K = 8
    MAX_CONTEXT_CHARS = 16000
    TEMPERATURE = 0.1
    NUM_CTX = 8192

    # 智能回退阈值（余弦距离，越低越相关）
    # 当检索结果平均距离 > RELEVANCE_THRESHOLD 时，触发通用知识回退
    # 推荐范围：0.5（严格）~ 0.8（宽松）
    RELEVANCE_THRESHOLD = 0.65
    
    # 数据路径
    JSONL_PATH = PROJECT_ROOT / "rag" / "data" / "jsonl" / "rag_chunks.jsonl"
    
    # 批处理配置
    BATCH_SIZE = 16
    MIN_TEXT_CHARS = 20
    
    # Flask 配置
    SECRET_KEY = 'siloxane-rag-secret-key-2024'
    HOST = '0.0.0.0'
    PORT = 5000
    DEBUG = True


# 创建全局配置实例
config = Config()