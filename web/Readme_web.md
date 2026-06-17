# web
## ProjectTree
web/
├─ backend/
│  └─ app.py
└─ frontend/
   ├─ static/
   │  ├─ css/
   │  │  └─ style.css
   │  └─ js/
   │     └─ app.js
   └─ templates/
      └─ index.html

## web introduction
web/backend/
├── app.py                  # Flask 应用入口（精简到 100 行以内）
├── config.py               # 配置管理
├── services/
│   ├── __init__.py
│   ├── ollama_service.py  # Ollama API 服务
│   ├── chroma_service.py  # ChromaDB 服务
│   └── rag_service.py     # RAG 核心业务逻辑
├── routes/
│   ├── __init__.py
│   ├── main_routes.py     # 主页面路由
│   └── api_routes.py      # API 路由
└── utils/
    ├── __init__.py
    └── helpers.py         # 通用工具函数

## 运行逻辑
用户问题（Web 界面）
        ↓
前端发送请求到后端 API（/api/chat 或 /api/chat_stream）
        ↓
后端接收问题和参数（top_k、temperature 等）
        ↓
使用 Ollama（bge-m3:latest）为问题生成向量嵌入
        ↓
查询 ChromaDB 集合获取 top_k 个相关文本块
        ↓
从检索到的文本块构建上下文（标题、DOI、章节、正文、元数据）
        ↓
构造包含 RAG 规则和约束的系统提示词
        ↓
将上下文 + 问题发送给 Ollama（Siloxane:latest）
        ↓
流式或同步返回答案到前端
        ↓
显示答案及来源引用 [1]、[2]、[3]...

## 文件功能介绍
### backend/app.py
这是核心的 Flask 后端应用，实现了完整的 RAG（检索增强生成）系统。

**核心功能：**
- **Ollama 集成**：提供生成向量嵌入（`ollama_embed`）和对话补全（`ollama_chat`、`ollama_chat_stream`）的函数
- **ChromaDB 管理**：管理向量数据库连接和文档检索（`get_collection`、`retrieve`）
- **上下文构建**：从检索到的文本块中构建丰富的上下文，包含元数据（标题、DOI、期刊、章节、关键词、方法等）
- **RAG 流水线**：实现完整的检索增强生成工作流，支持可配置参数（TOP_K、MAX_CONTEXT_CHARS、TEMPERATURE、NUM_CTX）
- **RESTful API**：暴露多个 API 端点：
  - `/api/chat` - 同步问答端点
  - `/api/chat_stream` - 流式响应端点，用于实时显示答案
  - `/api/retrieve` - 纯检索端点（不含 LLM 生成）
  - `/api/check` - 服务健康检查（Ollama + ChromaDB 状态）
  - `/api/stats` - 数据库统计信息（文档数量、唯一标题数、期刊数、年份范围）
- **错误处理**：全面的服务可用性检查和日志记录

**配置项：**
- Chroma 目录：`rag/data/chroma_siloxane`
- 集合名称：`siloxane_rag_chunks_bge_m3`
- 嵌入模型：`bge-m3:latest`
- 生成模型：`Siloxane:latest`
- 默认 TOP_K：8
- 最大上下文长度：16000 字符
- 温度参数：0.1（用于确定性响应）

### frontend/templates/index.html
这是使用 HTML5 和 Jinja2 模板引擎构建的主 Web 界面模板。

**功能特性：**
- **响应式设计**：现代化 UI，包含头部、状态栏和双面板布局（聊天区 + 来源区）
- **系统状态监控**：实时显示 Ollama 服务状态、ChromaDB 状态和文档数量
- **交互式聊天界面**：
  - 问题输入框，支持调整 Top-K 参数
  - 聊天记录显示，区分用户和助手消息
  - 欢迎消息和使用说明
  - 清空对话功能
- **来源引用展示**：显示检索到的文献来源，包含排名、标题、年份、期刊、DOI、章节信息和检索距离
- **加载状态**：查询处理和答案生成过程中的视觉反馈
- **流式支持**：使用流式模式时实现打字机效果实时显示答案

### frontend/static/css/style.css
全面的 CSS 样式表，为 Web 应用提供现代、简洁的样式设计。

**设计元素：**
- 针对可读性和专业外观优化的配色方案
- 支持各种屏幕尺寸的响应式布局
- 样式化组件：按钮、输入框、卡片、状态指示器
- 加载状态和消息过渡的动画效果
- 代码块和结构化数据显示的语法高亮

### frontend/static/js/app.js
客户端 JavaScript 应用，处理所有前端交互和 API 通信。

**核心功能：**
- **服务健康检查**：通过 `/api/check` 端点定期检查 Ollama 和 ChromaDB 服务可用性
- **聊天管理**：
  - 通过 `/api/chat` 或 `/api/chat_stream` 向后台发送用户问题
  - 处理同步和流式响应
  - 在浏览器内存中维护聊天历史
  - 为流式答案实现打字机效果
- **来源展示**：格式化并显示检索到的文献来源及其元数据
- **UI 更新**：动态更新状态栏、聊天历史和来源面板
- **错误处理**：为服务失败显示用户友好的错误消息
- **参数控制**：允许用户调整 Top-K 检索参数
- **会话管理**：支持清空聊天历史和开始新对话