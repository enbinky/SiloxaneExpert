import json
import hashlib
from pathlib import Path

import requests
import chromadb
from tqdm import tqdm


# ===================== 基础配置 =====================

JSONL_PATH = Path("rag/data/jsonl/rag_chunks.jsonl")

CHROMA_DIR = "rag/data/chroma_siloxane"
COLLECTION_NAME = "siloxane_rag_chunks_bge_m3"

OLLAMA_BASE_URL = "http://localhost:11434"
EMBED_MODEL = "bge-m3:latest"

BATCH_SIZE = 16
REBUILD = True

# 太短的 chunk 没有实际检索价值，例如 "Crystal data"
MIN_TEXT_CHARS = 20

# ===================================================


def to_plain_text(value):
    """
    把 list / dict / None 等字段转成适合拼接和存入 metadata 的字符串。
    """
    if value is None:
        return ""

    if isinstance(value, list):
        if len(value) == 0:
            return ""
        return "; ".join([str(x) for x in value])

    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)

    return str(value)

def metadata_value(value):
    """
    Chroma metadata 只适合 str / int / float / bool。
    list 和 dict 需要转成 JSON 字符串。
    """
    if value is None:
        return ""

    if isinstance(value, (str, int, float, bool)):
        return value

    return json.dumps(value, ensure_ascii=False)

def make_chroma_id(row, idx):
    """
    不直接用 chunk_id 作为 Chroma ID。
    因为你的 chunk_id 里有逗号、括号等复杂字符。
    这里用 md5 做安全 ID，同时把原始 chunk_id 保存在 metadata 里。
    """
    raw_id = str(row.get("chunk_id", f"row_{idx}"))
    digest = hashlib.md5(raw_id.encode("utf-8")).hexdigest()
    return f"chunk_{idx}_{digest}"

def build_embedding_text(row):
    """
    用于 embedding 的文本。
    不只嵌入正文 text，而是把题名、章节、关键词、方法、基质等信息也加进去。
    这样检索“质谱方法”“污染物类别”“某类材料”等问题时更准。
    """
    title = to_plain_text(row.get("title"))
    doi = to_plain_text(row.get("doi"))
    year = to_plain_text(row.get("year"))
    journal = to_plain_text(row.get("journal"))

    section_title = to_plain_text(row.get("section_title"))
    section_type = to_plain_text(row.get("section_type"))

    keywords = to_plain_text(row.get("keywords"))
    pollutant_classes = to_plain_text(row.get("pollutant_classes"))
    methods = to_plain_text(row.get("methods"))
    environmental_matrices = to_plain_text(row.get("environmental_matrices"))
    organisms = to_plain_text(row.get("organisms"))

    text = to_plain_text(row.get("text"))

    parts = [
        f"Title: {title}",
        f"DOI: {doi}",
        f"Year: {year}",
        f"Journal: {journal}",
        f"Section title: {section_title}",
        f"Section type: {section_type}",
        f"Keywords: {keywords}",
        f"Pollutant classes: {pollutant_classes}",
        f"Methods: {methods}",
        f"Environmental matrices: {environmental_matrices}",
        f"Organisms: {organisms}",
        "",
        "Text:",
        text,
    ]

    return "\n".join([p for p in parts if p is not None])

def build_metadata(row, idx):
    """
    保存可追溯信息。
    后面回答时会用 title / doi / section_title / chunk_id 来展示来源。
    """
    meta = {
        "original_chunk_id": metadata_value(row.get("chunk_id")),
        "paper_id": metadata_value(row.get("paper_id")),
        "title": metadata_value(row.get("title")),
        "doi": metadata_value(row.get("doi")),
        "year": metadata_value(row.get("year")),
        "journal": metadata_value(row.get("journal")),
        "keywords": metadata_value(row.get("keywords")),
        "pollutant_classes": metadata_value(row.get("pollutant_classes")),
        "methods": metadata_value(row.get("methods")),
        "environmental_matrices": metadata_value(row.get("environmental_matrices")),
        "organisms": metadata_value(row.get("organisms")),
        "section_id": metadata_value(row.get("section_id")),
        "section_title": metadata_value(row.get("section_title")),
        "section_type": metadata_value(row.get("section_type")),
        "paragraph_id": metadata_value(row.get("paragraph_id")),
        "citations": metadata_value(row.get("citations")),
        "_row_index": idx,
    }

    return meta

def ollama_embed(texts):
    url = f"{OLLAMA_BASE_URL}/api/embed"

    payload = {
        "model": EMBED_MODEL,
        "input": texts,
    }

    response = requests.post(url, json=payload, timeout=600)

    if response.status_code != 200:
        raise RuntimeError(
            f"Ollama embedding 调用失败: {response.status_code}\n{response.text}"
        )

    data = response.json()

    if "embeddings" not in data:
        raise RuntimeError(f"Ollama 返回中没有 embeddings 字段:\n{data}")

    return data["embeddings"]

def load_chunks(jsonl_path):
    ids = []
    documents = []
    metadatas = []

    skipped_short = 0
    skipped_empty = 0

    with jsonl_path.open("r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            line = line.strip()

            if not line:
                continue

            row = json.loads(line)

            raw_text = to_plain_text(row.get("text")).strip()

            if not raw_text:
                skipped_empty += 1
                continue

            if len(raw_text) < MIN_TEXT_CHARS:
                skipped_short += 1
                continue

            chroma_id = make_chroma_id(row, idx)
            embedding_text = build_embedding_text(row)
            metadata = build_metadata(row, idx)

            ids.append(chroma_id)
            documents.append(embedding_text)
            metadatas.append(metadata)

    print(f"[INFO] 跳过空文本 chunks: {skipped_empty}")
    print(f"[INFO] 跳过过短 chunks: {skipped_short}")

    return ids, documents, metadatas

def main():
    if not JSONL_PATH.exists():
        raise FileNotFoundError(f"找不到文件: {JSONL_PATH}")

    print(f"[INFO] 读取 JSONL: {JSONL_PATH}")

    ids, documents, metadatas = load_chunks(JSONL_PATH)

    print(f"[INFO] 准备写入 Chroma 的 chunks 数量: {len(documents)}")

    if len(documents) == 0:
        raise RuntimeError("没有可写入的 chunk，请检查 text 字段。")

    client = chromadb.PersistentClient(path=CHROMA_DIR)

    if REBUILD:
        try:
            client.delete_collection(COLLECTION_NAME)
            print(f"[INFO] 已删除旧 collection: {COLLECTION_NAME}")
        except Exception:
            print("[INFO] 没有旧 collection，直接创建。")

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
        embedding_function=None,
    )

    for start in tqdm(range(0, len(documents), BATCH_SIZE), desc="Embedding + writing"):
        end = min(start + BATCH_SIZE, len(documents))

        batch_ids = ids[start:end]
        batch_docs = documents[start:end]
        batch_metas = metadatas[start:end]

        embeddings = ollama_embed(batch_docs)

        collection.upsert(
            ids=batch_ids,
            documents=batch_docs,
            metadatas=batch_metas,
            embeddings=embeddings,
        )

    print("\n[DONE] Chroma 向量库构建完成")
    print(f"[INFO] Chroma path: {CHROMA_DIR}")
    print(f"[INFO] Collection name: {COLLECTION_NAME}")
    print(f"[INFO] Collection count: {collection.count()}")


if __name__ == "__main__":
    main()