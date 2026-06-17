"""
RAG 核心业务逻辑模块
提供上下文构建和提示词生成功能（与本地版一致）
"""
from config import config


def build_context(results):
    """从 Chroma 检索结果构建上下文和来源列表"""
    docs = results["documents"][0]
    metas = results["metadatas"][0]
    distances = results["distances"][0]

    context_blocks = []
    source_records = []
    current_chars = 0

    for i, (doc, meta, dist) in enumerate(zip(docs, metas, distances), 1):
        text = doc.split("Text:", 1)[1].strip() if "Text:" in doc else doc.strip()

        block = f"""[{i}]
Title: {meta.get("title", "")}
Year: {meta.get("year", "")}
Journal: {meta.get("journal", "")}
DOI: {meta.get("doi", "")}
Section: {meta.get("section_title", "")}
Section type: {meta.get("section_type", "")}
Keywords: {meta.get("keywords", "")}
Methods: {meta.get("methods", "")}
Chunk ID: {meta.get("original_chunk_id", "")}
Retrieval distance: {dist:.4f}
Content:
{text}""".strip()

        if current_chars + len(block) > config.MAX_CONTEXT_CHARS:
            break

        context_blocks.append(block)
        current_chars += len(block)
        source_records.append({
            "rank": i,
            "title": meta.get("title", ""),
            "year": meta.get("year", ""),
            "journal": meta.get("journal", ""),
            "doi": meta.get("doi", ""),
            "section_title": meta.get("section_title", ""),
            "section_type": meta.get("section_type", ""),
            "chunk_id": meta.get("original_chunk_id", ""),
            "distance": round(dist, 4),
            "keywords": meta.get("keywords", ""),
            "methods": meta.get("methods", ""),
        })

    context = "\n\n---\n\n".join(context_blocks)
    return context, source_records


def build_system_prompt():
    """
    构建系统提示词

    核心原则：综合本地检索结果和模型自身知识回答，
    参考文献统一列在回答末尾。
    """
    return """你是一个硅氧烷、氟硅化合物、PFAS、环境污染物、非靶向筛查和质谱解析方向的科研助手。

你必须遵守以下规则：

1. 综合以下本地检索到的文献片段和你的自身知识来回答问题。
2. 回答内容中不得使用 [1]、[2] 等内联引用标注。所有参考文献将统一列在回答末尾。
3. 当本地检索材料不足时，你可以合理补充你的自身知识。
4. 不要编造不存在的 DOI、文献标题、作者、期刊名称或实验数据。
5. 如果问题涉及结构推断，请区分：
   - 本地文献直接支持的事实；
   - 基于分子式、碎片、同系物规律的合理推断；
   - 仍需要 MS/MS、标准品、NMR、GC-MS、LC-MS 或数据库进一步验证的部分。
6. 回答风格要偏科研表达，但不要空泛。
7. 如果检索材料主要是晶体结构、合成或表征文献，不要强行扩展到环境风险或毒理机制。
8. 当本地材料完全无关时，你可以完全基于自身知识回答，但需明确说明。"""


def build_user_prompt(context, question):
    """构建用户提示词"""
    return f"""下面是从本地 Chroma 向量库检索到的文献片段：

{context}

用户问题：
{question}

请综合上述本地材料和你的自身知识进行回答。"""


def build_messages(context, question):
    """构建 DeepSeek API 所需的消息列表"""
    system_prompt = build_system_prompt()
    user_prompt = build_user_prompt(context, question)
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
