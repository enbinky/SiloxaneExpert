# web/backend/routes/api_routes.py
"""
API 路由模块
提供所有 RESTful API 端点
"""
import json
import logging
from flask import Blueprint, request, jsonify, Response, stream_with_context
from config import config
from services.chroma_service import retrieve, build_vector_database, check_system_status, get_collection
from services.rag_service import build_context, build_system_prompt, build_user_prompt
from services.ollama_service import ollama_chat, ollama_chat_stream, check_model_exists

logger = logging.getLogger(__name__)

bp = Blueprint('api', __name__, url_prefix='/api')


@bp.route('/status')
def api_status():
    """系统状态 API"""
    status = check_system_status()
    return jsonify(status)


@bp.route('/retrieve', methods=['POST'])
def api_retrieve():
    """检索 API"""
    data = request.json
    question = data.get('question', '').strip()
    top_k = data.get('top_k', config.TOP_K)
    
    if not question:
        return jsonify({"error": "问题不能为空"}), 400
    
    try:
        results = retrieve(question, top_k)
        
        if results is None:
            return jsonify({
                "error": "向量库未构建或为空，请先构建向量库",
                "sources": []
            }), 404
        
        context, sources = build_context(results)
        
        return jsonify({
            "success": True,
            "sources": sources,
            "context_length": len(context),
        })
    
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
            return jsonify({
                "error": "向量库未构建或为空，请先构建向量库"
            }), 404

        context, sources = build_context(results)

        # 构建提示词（始终综合本地材料 + 模型自身知识）
        system_prompt = build_system_prompt()
        user_prompt = build_user_prompt(context, question)

        # 调用 Ollama
        answer = ollama_chat(system_prompt, user_prompt)

        return jsonify({
            "success": True,
            "answer": answer,
            "sources": sources,
        })

    except Exception as e:
        logger.error(f"问答出错: {e}")
        return jsonify({"error": str(e)}), 500


@bp.route('/ask/stream', methods=['POST'])
def api_ask_stream():
    """问答 API（流式）"""
    data = request.json
    question = data.get('question', '').strip()
    top_k = data.get('top_k', config.TOP_K)

    if not question:
        return jsonify({"error": "问题不能为空"}), 400

    def generate():
        try:
            # 检索
            logger.info("[生成器] 开始检索...")
            results = retrieve(question, top_k)

            if results is None:
                logger.warning("[生成器] 向量库为空")
                yield json.dumps({
                    "type": "error",
                    "message": "向量库未构建或为空，请先构建向量库"
                }, ensure_ascii=False) + "\n"
                return

            context, sources = build_context(results)
            logger.info(f"[生成器] 检索完成，来源数: {len(sources)}，context长度: {len(context)}")

            # 发送来源信息
            yield json.dumps({
                "type": "sources",
                "sources": sources
            }) + "\n"
            logger.info("[生成器] 已发送 sources")

            # 构建提示词（始终综合本地材料 + 模型自身知识）
            system_prompt = build_system_prompt()
            user_prompt = build_user_prompt(context, question)

            # 流式调用 Ollama — 先预检模型
            logger.info(f"[生成器] 检查模型: {config.GEN_MODEL}")
            model_check = check_model_exists()
            if not model_check["exists"]:
                logger.error(f"[生成器] {model_check['details']}")
                yield json.dumps({
                    "type": "error",
                    "message": model_check["details"]
                }, ensure_ascii=False) + "\n"
                return

            logger.info(f"[生成器] 开始调用 Ollama 模型: {config.GEN_MODEL}")
            response = ollama_chat_stream(system_prompt, user_prompt)
            logger.info(f"[生成器] Ollama 响应状态码: {response.status_code}")

            line_count = 0
            content_count = 0
            for line in response.iter_lines():
                if line:
                    line_count += 1
                    try:
                        chunk = json.loads(line.decode('utf-8') if isinstance(line, bytes) else line)
                        if chunk.get("done", False):
                            logger.info(f"[生成器] Ollama 流结束 (已处理 {line_count} 行, {content_count} 个非空内容块)")
                            yield json.dumps({
                                "type": "done"
                            }, ensure_ascii=False) + "\n"
                        else:
                            content = chunk.get("message", {}).get("content", "")
                            if content:
                                content_count += 1
                                yield json.dumps({
                                    "type": "content",
                                    "content": content
                                }, ensure_ascii=False) + "\n"
                    except json.JSONDecodeError as e:
                        logger.warning(f"[生成器] JSON解析错误: {e}, 原始数据: {line}")
                        continue

            logger.info(f"[生成器] iter_lines 循环结束，共 {line_count} 行")
            if line_count == 0:
                logger.error("[生成器] Ollama 返回了空流！模型可能不存在或返回格式异常")
                yield json.dumps({
                    "type": "error",
                    "message": f"模型 {config.GEN_MODEL} 未返回任何数据，请确认模型已安装: ollama pull {config.GEN_MODEL}"
                }, ensure_ascii=False) + "\n"

        except Exception as e:
            logger.error(f"[生成器] 异常: {e}", exc_info=True)
            yield json.dumps({
                "type": "error",
                "message": str(e)
            }, ensure_ascii=False) + "\n"
    
    return Response(stream_with_context(generate()), mimetype='application/x-ndjson')


@bp.route('/build', methods=['POST'])
def api_build():
    """构建向量库 API"""
    data = request.json
    rebuild = data.get('rebuild', False)
    
    try:
        result = build_vector_database(rebuild=rebuild)
        return jsonify({
            "success": True,
            "message": "向量库构建完成",
            "result": result
        })
    except Exception as e:
        logger.error(f"构建向量库出错: {e}")
        return jsonify({"error": str(e)}), 500


@bp.route('/stats')
def api_stats():
    """统计信息 API"""
    try:
        collection = get_collection()
        
        if collection is None:
            return jsonify({
                "exists": False,
                "count": 0
            })
        
        # 获取一些统计信息
        count = collection.count()
        
        # 获取部分元数据统计（采样）
        sample_size = min(100, count)
        if sample_size > 0:
            sample_results = collection.get(
                limit=sample_size,
                include=["metadatas"]
            )
            
            titles = set()
            journals = set()
            years = set()
            
            for meta in sample_results["metadatas"]:
                if meta.get("title"):
                    titles.add(meta["title"])
                if meta.get("journal"):
                    journals.add(meta["journal"])
                if meta.get("year"):
                    years.add(str(meta["year"]))
            
            stats = {
                "exists": True,
                "count": count,
                "unique_titles_sample": len(titles),
                "unique_journals_sample": len(journals),
                "year_range_sample": f"{min(years)}-{max(years)}" if years else "N/A",
            }
        else:
            stats = {
                "exists": True,
                "count": 0,
            }
        
        return jsonify(stats)
    
    except Exception as e:
        logger.error(f"获取统计信息出错: {e}")
        return jsonify({"error": str(e)}), 500