"""
基于本地 Ollama 的检索测试脚本
用于验证向量库构建质量和检索效果
"""

import json
import requests
import chromadb
from pathlib import Path


# ==================== 配置 ====================
CHROMA_DIR = "rag/data/chroma_siloxane"
COLLECTION_NAME = "siloxane_rag_chunks_bge_m3"

OLLAMA_BASE_URL = "http://localhost:11434"
EMBED_MODEL = "bge-m3:latest"

TOP_K = 5


# ==================== 工具函数 ====================

def check_ollama_service():
    """检查 Ollama 服务是否可用"""
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=10)
        if response.status_code == 200:
            print("✅ Ollama 服务正常运行")
            return True
        else:
            print(f"❌ Ollama 服务响应异常: {response.status_code}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"❌ 无法连接到 Ollama 服务: {e}")
        print("   提示: 请先运行 'ollama serve' 启动服务")
        return False


def ollama_embed(text):
    """调用 Ollama 生成 embedding"""
    url = f"{OLLAMA_BASE_URL}/api/embed"
    
    payload = {
        "model": EMBED_MODEL,
        "input": text,
    }
    
    response = requests.post(url, json=payload, timeout=300)
    
    if response.status_code != 200:
        raise RuntimeError(
            f"Ollama embedding 调用失败: {response.status_code}\n{response.text}"
        )
    
    data = response.json()
    return data["embeddings"][0]


def retrieve(question, top_k=TOP_K):
    """从 Chroma 检索相关文档"""
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    
    # 检查 collection 是否存在
    collections = client.list_collections()
    collection_names = [c.name for c in collections]
    
    if COLLECTION_NAME not in collection_names:
        print(f"❌ Collection '{COLLECTION_NAME}' 不存在")
        print(f"   可用的 collection: {collection_names}")
        print(f"   提示: 先运行 'python scripts/01_build_chroma.py' 构建向量库")
        return None
    
    collection = client.get_collection(COLLECTION_NAME)
    
    if collection.count() == 0:
        print(f"⚠️  Collection '{COLLECTION_NAME}' 为空，请先构建向量库")
        return None
    
    # 生成查询向量
    query_embedding = ollama_embed(question)
    
    # 检索
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )
    
    return results


def format_result(results, question):
    """格式化展示检索结果"""
    if not results:
        return
    
    docs = results["documents"][0]
    metas = results["metadatas"][0]
    distances = results["distances"][0]
    
    print(f"\n{'='*80}")
    print(f"查询问题: {question}")
    print(f"检索到 {len(docs)} 个相关文档 (top_k={TOP_K})")
    print(f"{'='*80}\n")
    
    for i, (doc, meta, dist) in enumerate(zip(docs, metas, distances), 1):
        # 提取正文（去掉前面的元数据部分）
        if "Text:" in doc:
            text = doc.split("Text:", 1)[1].strip()
        else:
            text = doc.strip()
        
        # 截断过长的文本
        if len(text) > 500:
            text_preview = text[:500] + "..."
        else:
            text_preview = text
        
        print(f"[{i}] 相似度距离: {dist:.4f} (越小越相关)")
        print(f"    标题: {meta.get('title', 'N/A')}")
        print(f"    DOI: {meta.get('doi', 'N/A')}")
        print(f"    年份: {meta.get('year', 'N/A')}")
        print(f"    期刊: {meta.get('journal', 'N/A')}")
        print(f"    章节: {meta.get('section_title', 'N/A')}")
        print(f"    关键词: {meta.get('keywords', 'N/A')}")
        print(f"    方法: {meta.get('methods', 'N/A')}")
        print(f"\n    内容预览:")
        print(f"    {text_preview}")
        print(f"\n{'-'*80}\n")


def run_test_queries():
    """运行一组测试查询"""
    
    test_queries = [
        {
            "question": "硅氧烷低聚物在质谱中如何识别？",
            "description": "测试质谱方法检索"
        },
        {
            "question": "环状硅氧烷的结构特征是什么？",
            "description": "测试结构信息检索"
        },
        {
            "question": "GC-MS 和 LC-MS 在硅氧烷分析中的应用",
            "description": "测试分析方法检索"
        },
        {
            "question": "硅氧烷的环境污染物分类",
            "description": "测试污染物分类检索"
        },
        {
            "question": "晶体结构 X-ray diffraction",
            "description": "测试晶体学信息检索"
        },
    ]
    
    print("\n" + "="*80)
    print("开始检索测试")
    print("="*80)
    
    for i, test_case in enumerate(test_queries, 1):
        print(f"\n\n{'#'*80}")
        print(f"测试 {i}/{len(test_queries)}: {test_case['description']}")
        print(f"{'#'*80}")
        
        try:
            results = retrieve(test_case["question"])
            if results:
                format_result(results, test_case["question"])
            else:
                print(f"⚠️  测试 {i} 未返回结果")
        except Exception as e:
            print(f"❌ 测试 {i} 出错: {e}")
            import traceback
            traceback.print_exc()


def interactive_mode():
    """交互式测试模式"""
    print("\n" + "="*80)
    print("交互式检索测试")
    print("输入 'quit' 或 'exit' 退出")
    print("="*80 + "\n")
    
    while True:
        question = input("请输入检索问题:\n> ").strip()
        
        if not question:
            continue
        
        if question.lower() in ['quit', 'exit', 'q']:
            print("退出测试")
            break
        
        try:
            results = retrieve(question)
            if results:
                format_result(results, question)
            else:
                print("未返回结果\n")
        except Exception as e:
            print(f"❌ 检索出错: {e}\n")


def main():
    print("="*80)
    print("Ollama + Chroma 检索测试工具")
    print("="*80)
    
    # 检查 Ollama 服务
    if not check_ollama_service():
        return
    
    # 显示数据库信息
    print(f"\nChroma 目录: {CHROMA_DIR}")
    print(f"Collection: {COLLECTION_NAME}")
    
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    collections = client.list_collections()
    
    if collections:
        print(f"\n可用的 Collection:")
        for coll in collections:
            print(f"  - {coll.name}: {coll.count()} 个文档")
    else:
        print("\n⚠️  没有找到任何 Collection")
        print("   请先运行: python scripts/01_build_chroma.py")
        return
    
    # 选择测试模式
    print("\n请选择测试模式:")
    print("  1. 运行预设测试查询")
    print("  2. 交互式测试")
    
    choice = input("\n请输入选项 (1/2): ").strip()
    
    if choice == '1':
        run_test_queries()
    elif choice == '2':
        interactive_mode()
    else:
        print("无效选项，运行预设测试...")
        run_test_queries()


if __name__ == "__main__":
    main()