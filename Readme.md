# Environment Requirements
## Tools
ollama==0.23.2
pip==26.1.1
docker==29.4.3
Grobid==0.9.0
### How to start Grobid
docker pull grobid/grobid:0.9.0
docker run -t --rm -p 8070:8070 grobid/grobid:0.9.0
How to access：
http://localhost:8070

## Virtual Environment
langchain_community==0.4.1
tqdm==4.67.3
lxml==6.1.0
chromadb==1.5.9
pandas==3.0.3
flask==3.1.3

```bash
pip install langchain_community
pip install tqdm
pip install lxml
pip install chromadb
pip install pandas
pip install flask
```

### 运行说明
```bash
# 启动 Web 应用（从项目根目录）
cd web/backend_online
set DEEPSEEK_API_KEY=your_api_key_here
python app.py

# 访问应用
# 打开浏览器访问：http://localhost:5001
```

# 项目综述：Siloxane IQAExpert
Siloxane IQAExpert 是一个面向 **硅氧烷（Siloxane）** 领域的 RAG（检索增强生成）智能问答系统，专为科研文献检索与专业知识问答设计。系统采用 **DeepSeek API**（deepseek-v4-flash）作为在线生成引擎，结合本地 **Ollama + ChromaDB** 提供向量嵌入与文献检索能力，兼顾云端大模型的强生成能力与本地私域知识库的精确召回。
---
## 核心架构
```
用户（Web 界面） ←→ Flask 后端（backend_online） ←→ DeepSeek API（deepseek-v4-flash）
                                                     ↕
                                          Ollama（bge-m3 Embedding）
                                                     ↕
                                            ChromaDB（向量数据库）
```
系统采用经典的三层 RAG 架构：Web 前端提供交互界面，Flask 后端（`backend_online`）编排检索与生成逻辑，DeepSeek API 负责高质量回答生成，本地 Ollama 提供文本向量嵌入，ChromaDB 负责文献向量的存储与相似性检索。
---
## 模块详解
### 1. RAG 知识库（`rag/`）
- 利用 Grobid 对 PDF 文献进行结构化解析，提取章节、段落、元数据等信息，生成 `rag_chunks.jsonl`（文本块 + 元数据）
- 通过 ChromaDB 向量数据库存储文献片段的 Embedding 向量，集合命名为 `siloxane_rag_chunks_bge_m3`
- 采用本地 Ollama 部署的 `bge-m3:latest` 作为 Embedding 模型，检索时综合匹配标题、DOI、章节、关键词、方法、基质等多维信息，显著提升领域相关文献的召回精度
- `rag/data/jsonl/` 目录下包含参考文献、章节划分、段落级元数据等补充信息，便于溯源与调试
### 2. 模型微调（`ollama_TrainingData/`）
- 提供标注训练数据 `data.jsonl`（约 120KB）及配套 `Modelfile`（基于 `qwen3.6:35b`），用于在 Ollama 平台上微调领域专用模型 `Siloxane:latest`
- **目标**：使基座 LLM 深入理解硅氧烷领域的专有术语、化学反应机理、材料性能表征及测试方法等专业知识，可作为替代生成方案本地运行
### 3. Web 应用（`web/backend_online/`）
- **后端（Flask）**：采用模块化分层架构
  - `deepseek_service.py` — 封装 DeepSeek API 调用（SSE 流式与非流式），使用 OpenAI 兼容接口
  - `chroma_service.py` — 封装 ChromaDB 检索与构建逻辑，嵌入调用本地 Ollama 的 bge-m3
  - `rag_service.py` — RAG 核心业务流程：检索 → 上下文拼装 → 构建 DeepSeek 消息
  - `api_routes.py` — 暴露 6 个 RESTful API 端点（`/api/status`、`/api/retrieve`、`/api/ask`、`/api/ask/stream`、`/api/build`、`/api/stats`）
- **前端（HTML/CSS/JS）**：响应式双面板设计，左侧聊天区、右侧文献来源面板，支持流式打字机效果、可调节 Top-K 参数，交互体验流畅
---
## 工作流程
```
用户提问 → bge-m3:latest（本地 Ollama 向量化）→ ChromaDB 检索 Top-K 相关块
    → 拼接上下文（标题/DOI/章节/正文）→ DeepSeek API（deepseek-v4-flash）生成回答
    → 返回带来源引用的结构化结果
```
---
## 关键技术栈
| 组件 | 技术选型 |
|------|---------|
| 生成模型 | deepseek-v4-flash（DeepSeek API） |
| Embedding 模型 | bge-m3:latest（Ollama 本地部署） |
| 向量数据库 | ChromaDB 1.5.9 |
| PDF 结构化解析 | Grobid 0.9.0（Docker） |
| Web 框架 | Flask 3.1.3（含 flask-cors） |
| 运行环境 | Python 3.x 虚拟环境 |
---
简而言之，这是一个面向硅氧烷研究人员的专业文献 RAG 问答工具，以 DeepSeek API 为在线生成引擎、本地 ChromaDB 为私域知识库，支持自然语言查询文献并返回带来源引用的专业回答。