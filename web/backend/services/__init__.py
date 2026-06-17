# web/backend/services/__init__.py
"""服务层模块"""
from .ollama_service import ollama_embed, ollama_chat, ollama_chat_stream
from .chroma_service import get_collection, retrieve, build_vector_database, check_system_status
from .rag_service import build_context, build_system_prompt, build_user_prompt

__all__ = [
    'ollama_embed',
    'ollama_chat',
    'ollama_chat_stream',
    'get_collection',
    'retrieve',
    'build_vector_database',
    'check_system_status',
    'build_context',
    'build_system_prompt',
    'build_user_prompt'
]