"""
API 路由模块
提供 DeepSeek API + 本地 ChromaDB 的 RAG 问答接口
"""
import json
import logging
from flask import Blueprint, request, jsonify, Response, stream_with_context
from config import config
from services.chroma_service import retrieve, build_vector_database, check_system_status, get_collection
from services.rag_service import build_context, build_messages
from services.deepseek_service import deepseek_chat, deepseek_chat_stream

logger = logging.getLogger(__name__)

bp = Blueprint('api', __name__, url_prefix='/api')


def format_references(sources):
    """将来源列表格式化为文末参考文献"""
    if not sources:
        return ""
    lines = ["\n\n---\n**参考文献**\n"]
    for src in sources:
        parts = []
        if src.get("title"):
            parts.append(src["title"])
        if src.get("journal"):
            parts.append(src["journal"])
        if src.get("year"):
            parts.append(str(src["year"]))
        entry = " | ".join(parts)
        if src.get("doi"):
            entry += f" | DOI: {src['doi']}"
        lines.append(f"[{src['rank']}] {entry}")
    return "\n".join(lines)


@bp.route('/status')
def api_status():
    """系统状态 API"""
    status = check_system_status()
    return jsonify(status)


@bp.route('/retrieve', methods=['POST'])
def api_retrieve():
    """检索 API（仅检索，不生成回答）"""
    data = request.json
    question = data.get('question', '').strip()
    top_k = data.get('top_k', config.TOP_K)

    if not question:
        return jsonify({"error": "问题不能为空"}), 400

    try:
        results = retrieve(question, top_k)
        if results is None:
            return jsonify({"error": "向量库未构建或为空，请先构建向量库", "sources": []}), 404
        context, sources = build_context(results)
        return jsonify({"success": True, "sources": sources, "context_length": len(context)})
    except Exception as e:
        logger.error(f"检索出错: {e}")
        return jsonify({"error": str(e)}), 500


@bp.route('/ask', methods=['POST'])
def api_ask():
    """问答 API（非流式）"""
    data = request.json
    question = data.get('question', '').strip()
    top_k = data.get('top_k', config.TOP_K)

    if not question:
        return jsonify({"error": "问题不能为空"}), 400

    try:
        # 检索
        results = retrieve(question, top_k)
        if results is None:
            return jsonify({"error": "向量库未构建或为空，请先构建向量库"}), 404

        context, sources = build_context(results)

        # 构建消息（始终综合本地材料 + 模型自身知识）
        messages = build_messages(context, question)

        # 调用 DeepSeek API
        answer = deepseek_chat(messages)

        # 在回答末尾追加参考文献
        references = format_references(sources)
        answer_with_refs = answer + references if references else answer

        return jsonify({"success": True, "answer": answer_with_refs, "sources": sources})
    except Exception as e:
        logger.error(f"问答出错: {e}")
        return jsonify({"error": str(e)}), 500


@bp.route('/ask/stream', methods=['POST'])
def api_ask_stream():
    """问答 API（流式—SSE 转 NDJSON）"""
    data = request.json
    question = data.get('question', '').strip()
    top_k = data.get('top_k', config.TOP_K)

    if not question:
        return jsonify({"error": "问题不能为空"}), 400

    def generate():
        try:
            # 检索
            results = retrieve(question, top_k)
            if results is None:
                yield json.dumps({"type": "error", "message": "向量库未构建或为空，请先构建向量库"}, ensure_ascii=False) + "\n"
                return

            context, sources = build_context(results)

            # 发送来源信息
            yield json.dumps({"type": "sources", "sources": sources}) + "\n"

            # 构建消息（始终综合本地材料 + 模型自身知识）
            messages = build_messages(context, question)

            # 流式调用 DeepSeek
            content_count = 0
            for content in deepseek_chat_stream(messages):
                content_count += 1
                yield json.dumps({"type": "content", "content": content}, ensure_ascii=False) + "\n"

            # 在流末尾追加参考文献
            references = format_references(sources)
            if references:
                yield json.dumps({"type": "content", "content": references}, ensure_ascii=False) + "\n"

            yield json.dumps({"type": "done"}) + "\n"
            logger.info(f"[生成器] 流式完成，共 {content_count} 个内容块")

        except Exception as e:
            logger.error(f"[生成器] 异常: {e}", exc_info=True)
            yield json.dumps({"type": "error", "message": str(e)}, ensure_ascii=False) + "\n"

    return Response(stream_with_context(generate()), mimetype='application/x-ndjson')


@bp.route('/build', methods=['POST'])
def api_build():
    """构建向量库 API（使用本地 Ollama 嵌入）"""
    data = request.json
    rebuild = data.get('rebuild', False)
    try:
        result = build_vector_database(rebuild=rebuild)
        return jsonify({"success": True, "message": "向量库构建完成", "result": result})
    except Exception as e:
        logger.error(f"构建向量库出错: {e}")
        return jsonify({"error": str(e)}), 500


@bp.route('/stats')
def api_stats():
    """统计信息 API"""
    try:
        collection = get_collection()
        if collection is None:
            return jsonify({"exists": False, "count": 0})
        count = collection.count()
        sample_size = min(100, count)
        if sample_size > 0:
            sample = collection.get(limit=sample_size, include=["metadatas"])
            titles, journals, years = set(), set(), set()
            for meta in sample["metadatas"]:
                if meta.get("title"): titles.add(meta["title"])
                if meta.get("journal"): journals.add(meta["journal"])
                if meta.get("year"): years.add(str(meta["year"]))
            stats = {
                "exists": True, "count": count,
                "unique_titles_sample": len(titles),
                "unique_journals_sample": len(journals),
                "year_range_sample": f"{min(years)}-{max(years)}" if years else "N/A",
            }
        else:
            stats = {"exists": True, "count": 0}
        return jsonify(stats)
    except Exception as e:
        logger.error(f"获取统计信息出错: {e}")
        return jsonify({"error": str(e)}), 500
