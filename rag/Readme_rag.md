# ProjectTree
rag/
├─ data/
│  ├─ jsonl/
│  │  ├─ rag_chunks.jsonl
│  │  ├─ sections.jsonl
│  │  ├─ paragraphs.jsonl
│  │  └─ references.jsonl
│  └─ chroma_siloxane/
└─ scripts/
    ├─ 01_build_chroma.py
    └─ test.py

# 运行逻辑

整个 RAG 流程分为四个阶段：

## 1. 数据层

核心数据源是 `rag_chunks.jsonl`，每条记录是一个论文片段，包含 text、title、section_title、keywords、methods、environmental_matrices 等字段。
`sections.jsonl`、`paragraphs.jsonl`、`references.jsonl` 作为元数据补充，不直接参与向量化。

## 2. 向量库构建（01_build_chroma.py）
```
rag_chunks.jsonl
      ↓
拼装 embedding_text（title + section + keywords + methods + text 等）
      ↓
bge-m3:latest 批量向量化（每批 16 条）
      ↓
写入 ChromaDB（rag/data/chroma_siloxane/）
      ↓
Collection: siloxane_rag_chunks_bge_m3（余弦相似度）
```
调用 Ollama 的 `/api/embed` 接口生成 embedding，存入 Chroma 持久化向量库。

## 3. 语义检索（test.py）
```
用户问题
      ↓
bge-m3:latest 向量化
      ↓
Chroma 相似度检索
      ↓
返回 top_k 条结果（含 document + metadata + distance）
```
检索结果包含标题、DOI、章节、原文内容预览等信息，用于后续生成回答时的上下文引用。

## 4. 回答生成（下游环节）
```
检索到的 chunks + 用户问题
      ↓
拼入 prompt 上下文
      ↓
交给 siloxane:latest 生成最终回答
```
当前脚本只覆盖第 2-3 阶段，第 4 阶段由后续的 Web 应用或问答接口完成。

# 文件功能介绍
## 01_build_chroma.py
这是一个构建 Chroma 向量数据库的脚本，将 JSONL 格式的文献片段转换为可检索的向量库。
核心功能：
将文本数据 → Embedding 向量 → ChromaDB 存储
## test.py
test.py 是基于本地 Ollama 的 Chroma 向量库检索测试脚本，运行时先检查 Ollama 服务是否可用，然后连接 rag/data/chroma_siloxane 目录下的向量库，提供两种测试模式：预设模式会自动运行 5 个覆盖质谱方法、结构特征、分析方法、污染物分类和晶体学信息等维度的测试查询；交互模式则允许你自由输入问题进行实时检索。两种模式都通过调用 Ollama 的 bge-m3 模型将问题转为 embedding 向量，从 Chroma 中检索 top-5 最相关文档，并展示相似度距离、标题、DOI、章节和内容预览等信息，用于验证 01_build_chroma.py 构建的向量库质量。

输出：
[INFO] 读取 JSONL: rag\data\jsonl\rag_chunks.jsonl
[INFO] 跳过空文本 chunks: 0
[INFO] 准备写入 Chroma 的 chunks 数量: 26318
[INFO] 已删除旧 collection: siloxane_rag_chunks_bge_m3
[DONE] Chroma 向量库构建完成
[INFO] Chroma path: rag/data/chroma_siloxane
[INFO] Collection name: siloxane_rag_chunks_bge_m3
[INFO] Collection count: 26318
