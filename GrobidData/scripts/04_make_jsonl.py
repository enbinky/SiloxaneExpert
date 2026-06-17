"""
JSONL 格式转换 + 质量控制
读取 data/json_clean/ 的文献 JSON，产出四种 JSONL 数据。
"""
import json
from pathlib import Path

# ==================== 配置 ====================

IN_DIR = Path("data/json_clean")
OUT_DIR = Path("data/jsonl")
OUT_DIR.mkdir(parents=True, exist_ok=True)

RAG_SYNC_DIR = Path("../rag/data/jsonl")
RAG_SYNC_DIR.mkdir(parents=True, exist_ok=True)

MIN_TEXT_CHARS = 50             # 低于此长度的 chunk 跳过
SKIP_SECTION_TYPES = {"references", "supplementary"}  # 整节跳过

OUTPUT_FILES = {
    "rag_chunks": "rag_chunks.jsonl",
    "sections": "sections.jsonl",
    "paragraphs": "paragraphs.jsonl",
    "references": "references.jsonl",
}

# Embedding 文本中需要保留的字段（空值自动跳过）
EMBEDDING_FIELDS = [
    "title", "doi", "year", "journal", "keywords",
    "section_title", "section_type",
    "pollutant_classes", "methods",
    "environmental_matrices", "organisms",
]


# ==================== 工具函数 ====================

def write_jsonl(path, records):
    with path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def to_str(value):
    """统一转字符串，list/dict/None 都处理"""
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        if not value:
            return ""
        return "; ".join(str(x) for x in value) if isinstance(value, list) else json.dumps(value, ensure_ascii=False)
    return str(value)


def skip_section(sec) -> bool:
    """检查是否应该跳过整个 section"""
    sec_type = sec.get("section_type", "")
    sec_title = sec.get("section_title", "").lower()
    if sec_type in SKIP_SECTION_TYPES:
        return True
    # "references" 标题但未被归类为 references 类型的也跳过
    if sec_title in ("references", "bibliography", "cited literature"):
        return True
    return False


def is_valid_chunk(text: str) -> bool:
    """判断 chunk 是否有检索价值"""
    text = text.strip()
    if not text:
        return False
    if len(text) < MIN_TEXT_CHARS:
        return False
    # 纯数字/符号/单字母段落跳过
    alpha_count = sum(1 for c in text if c.isalpha())
    if alpha_count < 5:
        return False
    return True


def pick_meta(record: dict, fields: list[str]) -> dict:
    """只保留非空的元数据字段，减少 embedding 噪声"""
    return {f: record[f] for f in fields if record.get(f)}


# ==================== 主逻辑 ====================

def build_base_meta(article: dict) -> dict:
    """从文献中提取公共元数据"""
    meta = article["metadata"]
    derived = article.get("derived", {})
    return {
        "paper_id": article["paper_id"],
        "title": to_str(meta.get("title")),
        "doi": to_str(meta.get("doi")),
        "year": meta.get("year"),
        "journal": to_str(meta.get("journal")),
        "keywords": meta.get("keywords", []),
        "pollutant_classes": derived.get("pollutant_classes", []),
        "methods": derived.get("methods", []),
        "environmental_matrices": derived.get("environmental_matrices", []),
        "organisms": derived.get("organisms", []),
    }


def process_article(article: dict, rag_records: list, sec_records: list,
                    para_records: list, ref_records: list):
    """处理单篇文献，产出四种记录"""
    paper_id = article["paper_id"]
    base_meta = build_base_meta(article)

    # ---------- abstract ----------
    abstract_text = article.get("abstract", {}).get("text", "").strip()
    if abstract_text and is_valid_chunk(abstract_text):
        rag_records.append({
            "chunk_id": f"{paper_id}_abstract",
            **base_meta,
            "section_title": "Abstract",
            "section_type": "abstract",
            "text": abstract_text,
            "citations": [],
        })

    # ---------- body sections & paragraphs ----------
    for sec in article.get("body", []):
        if skip_section(sec):
            continue

        # 段落级别 —— 每条 rag_records + para_records
        for p in sec.get("paragraphs", []):
            text = p.get("text", "").strip()
            if not is_valid_chunk(text):
                continue

            chunk_id = f"{paper_id}_{sec.get('section_id', '')}_{p.get('paragraph_id', '')}"

            record = {
                "chunk_id": chunk_id,
                **base_meta,
                "section_id": sec.get("section_id", ""),
                "section_title": to_str(sec.get("section_title")),
                "section_type": sec.get("section_type", ""),
                "paragraph_id": p.get("paragraph_id", ""),
                "text": text,
                "citations": p.get("citations", []),
            }

            rag_records.append(record)
            para_records.append(record)

        # 章节级别
        sec_text = " ".join(
            p.get("text", "") for p in sec.get("paragraphs", [])
        ).strip()
        if is_valid_chunk(sec_text):
            sec_records.append({
                **base_meta,
                "section_id": sec.get("section_id", ""),
                "section_title": to_str(sec.get("section_title")),
                "section_type": sec.get("section_type", ""),
                "text": sec_text,
            })

    # ---------- references ----------
    for ref in article.get("references", []):
        ref_records.append({
            "paper_id": paper_id,
            "source_title": to_str(base_meta["title"]),
            **ref,
        })


def main():
    files = sorted(IN_DIR.glob("*.full.json"))
    print(f"读取 {len(files)} 篇文献...")

    rag_records = []
    section_records = []
    paragraph_records = []
    reference_records = []

    for file in files:
        article = json.loads(file.read_text(encoding="utf-8"))
        process_article(article, rag_records, section_records,
                        paragraph_records, reference_records)

    # 写入本地目录 + 同步到 rag 目录
    outputs = {
        "rag_chunks": rag_records,
        "sections": section_records,
        "paragraphs": paragraph_records,
        "references": reference_records,
    }

    for name, records in outputs.items():
        filename = OUTPUT_FILES[name]
        write_jsonl(OUT_DIR / filename, records)
        write_jsonl(RAG_SYNC_DIR / filename, records)

    print(f"\n{'='*50}")
    print(f"  RAG chunks:    {len(rag_records):>6}")
    print(f"  Sections:      {len(section_records):>6}")
    print(f"  Paragraphs:    {len(paragraph_records):>6}")
    print(f"  References:    {len(reference_records):>6}")
    print(f"{'='*50}")

    # 打印过滤统计
    skipped = sum(
        1 for file in files
        for sec in json.loads(file.read_text(encoding="utf-8")).get("body", [])
        if skip_section(sec)
        for _ in sec.get("paragraphs", [])
    )
    if skipped:
        print(f"  (跳过 {skipped} 个参考文献/补充材料段落)")


if __name__ == "__main__":
    main()
