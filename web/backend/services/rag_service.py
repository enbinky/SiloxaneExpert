# web/backend/services/rag_service.py
"""
RAG 核心业务逻辑模块
提供上下文构建和提示词生成功能
"""
from config import config


def build_context(results):
    """
    构建上下文和来源信息

    Args:
        results: Chroma 检索结果

    Returns:
        tuple: (context_str, source_records)
            - context_str: 格式化的上下文字符串
            - source_records: 来源记录列表
    """
    docs = results["documents"][0]
    metas = results["metadatas"][0]
    distances = results["distances"][0]

    context_blocks = []
    source_records = []
    current_chars = 0

    for i, (doc, meta, dist) in enumerate(zip(docs, metas, distances), 1):
        # 提取正文
        if "Text:" in doc:
            text = doc.split("Text:", 1)[1].strip()
        else:
            text = doc.strip()

        title = meta.get("title", "")
        doi = meta.get("doi", "")
        year = meta.get("year", "")
        journal = meta.get("journal", "")
        section_title = meta.get("section_title", "")
        section_type = meta.get("section_type", "")
        original_chunk_id = meta.get("original_chunk_id", "")
        keywords = meta.get("keywords", "")
        methods = meta.get("methods", "")

        block = f"""[{i}]
Title: {title}
Year: {year}
Journal: {journal}
DOI: {doi}
Section: {section_title}
Section type: {section_type}
Keywords: {keywords}
Methods: {methods}
Chunk ID: {original_chunk_id}
Retrieval distance: {dist:.4f}
Content:
{text}""".strip()

        if current_chars + len(block) > config.MAX_CONTEXT_CHARS:
            break

        context_blocks.append(block)
        current_chars += len(block)

        source_records.append({
            "rank": i,
            "title": title,
            "year": year,
            "journal": journal,
            "doi": doi,
            "section_title": section_title,
            "section_type": section_type,
            "chunk_id": original_chunk_id,
            "distance": round(dist, 4),
            "keywords": keywords,
            "methods": methods,
        })

    context = "\n\n---\n\n".join(context_blocks)
    return context, source_records


def build_system_prompt():
    """
    构建系统提示词

    核心原则：综合本地检索结果和模型自身知识回答，
    并明确区分哪些内容来自本地文献、哪些来自模型自身知识。

    Returns:
        str: 系统提示词
    """
    return """你是一个硅氧烷、氟硅化合物、PFAS、环境污染物、非靶向筛查和质谱解析方向的科研助手。

你必须遵守以下规则：

1. 综合以下本地检索到的文献片段和你的自身知识来回答问题。
2. 回答中涉及具体文献内容时，使用 [1]、[2]、[3] 编号对应相应的检索片段。
3. 当本地检索材料不足时，你可以补充你的自身知识，但必须明确区分：
   - 本地文献直接支持的事实 → 使用 [1][2] 等引用标注；
   - 基于你自身知识补充的内容 → 在相应位置说明"基于模型自身知识"或"需进一步文献确认"。
4. 不要编造不存在的 DOI、文献标题、作者、期刊名称或实验数据。
5. 如果问题涉及结构推断，请区分：
   - 本地文献直接支持的事实；
   - 基于分子式、碎片、同系物规律的合理推断；
   - 仍需要 MS/MS、标准品、NMR、GC-MS、LC-MS 或数据库进一步验证的部分。
6. 回答风格要偏科研表达，但不要空泛。
7. 如果检索材料主要是晶体结构、合成或表征文献，不要强行扩展到环境风险或毒理机制。
8. 当本地材料完全无关时，你可以完全基于自身知识回答，但需明确说明。"""


def build_user_prompt(context, question):
    """
    构建用户提示词

    Args:
        context: 检索到的上下文字符串
        question: 用户问题

    Returns:
        str: 用户提示词
    """
    return f"""下面是从本地 Chroma 向量库检索到的文献片段：

{context}

用户问题：
{question}

请综合上述本地材料和你的自身知识进行回答。"""
