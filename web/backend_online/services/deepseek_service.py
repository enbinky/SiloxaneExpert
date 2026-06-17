"""
DeepSeek API 服务模块
通过 OpenAI 兼容接口调用 DeepSeek 模型
"""
import json
import logging
import requests
from config import config

logger = logging.getLogger(__name__)


def _headers():
    api_key = config.DEEPSEEK_API_KEY
    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY 未设置，请在环境变量中配置")
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def deepseek_chat(messages, temperature=None, stream=False):
    """
    调用 DeepSeek Chat API（非流式）

    Args:
        messages: 消息列表 [{"role": "system"/"user"/"assistant", "content": "..."}]
        temperature: 温度参数
        stream: 是否流式

    Returns:
        str: 模型回答（非流式时）
        requests.Response: 流式响应对象（流式时）
    """
    url = f"{config.DEEPSEEK_BASE_URL}/chat/completions"
    temperature = temperature if temperature is not None else config.TEMPERATURE

    payload = {
        "model": config.GEN_MODEL,
        "messages": messages,
        "temperature": temperature,
        "stream": stream,
    }

    response = requests.post(
        url,
        headers=_headers(),
        json=payload,
        timeout=(30, 120),
        stream=stream,
    )

    if response.status_code == 401:
        raise RuntimeError("DeepSeek API 密钥无效，请检查 DEEPSEEK_API_KEY")
    if response.status_code == 429:
        raise RuntimeError("DeepSeek API 请求过于频繁，请稍后重试")
    if response.status_code != 200:
        error_text = response.text[:500] if response.text else "无响应体"
        raise RuntimeError(f"DeepSeek API 调用失败 (HTTP {response.status_code}): {error_text}")

    if stream:
        return response

    data = response.json()
    return data["choices"][0]["message"]["content"]


def deepseek_chat_stream(messages, temperature=None):
    """流式调用 DeepSeek Chat API，返回迭代器 (content_chunks)"""
    response = deepseek_chat(messages, temperature=temperature, stream=True)
    return _parse_sse(response)


def _parse_sse(response):
    """
    解析 SSE (Server-Sent Events) 流，逐段 yield content
    DeepSeek 返回格式：
      data: {"choices":[{"delta":{"content":"..."},"index":0}]}
      data: [DONE]
    """
    for line in response.iter_lines(decode_unicode=True):
        if not line:
            continue
        # SSE 数据行以 "data: " 开头
        if line.startswith("data: "):
            data_str = line[6:].strip()
            if data_str == "[DONE]":
                return
            try:
                chunk = json.loads(data_str)
                delta = chunk.get("choices", [{}])[0].get("delta", {})
                content = delta.get("content", "")
                if content:
                    yield content
            except json.JSONDecodeError:
                logger.warning(f"SSE 解析失败: {data_str[:200]}")
                continue
