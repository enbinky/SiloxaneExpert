# web/backend/services/ollama_service.py
"""
Ollama API 服务模块
提供与 Ollama 的交互功能
"""
import json
import logging
import requests
from config import config

logger = logging.getLogger(__name__)


def ollama_embed(text):
    """
    调用 Ollama 生成 embedding
    
    Args:
        text: 需要向量化的文本
        
    Returns:
        list: 向量嵌入
        
    Raises:
        RuntimeError: 当 Ollama 调用失败时
    """
    url = f"{config.OLLAMA_BASE_URL}/api/embed"
    payload = {
        "model": config.EMBED_MODEL,
        "input": text,
    }
    
    response = requests.post(url, json=payload, timeout=300)
    
    if response.status_code != 200:
        raise RuntimeError(f"Ollama embedding 调用失败: {response.status_code}\n{response.text}")
    
    data = response.json()
    return data["embeddings"][0]


def check_model_exists(model_name=None):
    """检查 Ollama 上是否存在指定模型"""
    model_name = model_name or config.GEN_MODEL
    url = f"{config.OLLAMA_BASE_URL}/api/tags"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return {"exists": False, "details": f"无法连接 Ollama: {resp.status_code}"}
        models = resp.json().get("models", [])
        for m in models:
            if model_name in m.get("name", ""):
                return {"exists": True, "details": f"模型 {model_name} 已安装"}
        available = [m.get("name", "?") for m in models]
        return {"exists": False, "details": f"模型 '{model_name}' 未安装。可用模型: {available}"}
    except requests.exceptions.RequestException as e:
        return {"exists": False, "details": f"连接 Ollama 失败: {e}"}


def ollama_chat_stream(system_prompt, user_prompt):
    """
    流式调用 Ollama chat
    
    Args:
        system_prompt: 系统提示词
        user_prompt: 用户问题
        
    Returns:
        requests.Response: 流式响应对象
        
    Raises:
        RuntimeError: 当 Ollama 调用失败时
    """
    url = f"{config.OLLAMA_BASE_URL}/api/chat"
    payload = {
        "model": config.GEN_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "stream": True,
        "options": {
            "temperature": config.TEMPERATURE,
            "num_ctx": config.NUM_CTX,
        },
    }
    response = requests.post(url, json=payload, stream=True, timeout=(30, 600))

    if response.status_code != 200:
        error_text = response.text[:500] if response.text else "无响应体"
        raise RuntimeError(f"Ollama chat 调用失败 (HTTP {response.status_code}): {error_text}")
    
    return response


def ollama_chat(system_prompt, user_prompt):
    """
    非流式调用 Ollama chat
    
    Args:
        system_prompt: 系统提示词
        user_prompt: 用户问题
        
    Returns:
        str: AI 生成的回答
        
    Raises:
        RuntimeError: 当 Ollama 调用失败时
    """
    url = f"{config.OLLAMA_BASE_URL}/api/chat"
    payload = {
        "model": config.GEN_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "stream": False,
        "options": {
            "temperature": config.TEMPERATURE,
            "num_ctx": config.NUM_CTX,
        },
    }
    
    response = requests.post(url, json=payload, timeout=600)
    
    if response.status_code != 200:
        raise RuntimeError(f"Ollama chat 调用失败: {response.status_code}\n{response.text}")
    
    return response.json()["message"]["content"]