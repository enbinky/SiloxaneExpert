# web/backend/utils/helpers.py
"""
通用工具函数模块
提供数据处理、ID 生成等辅助功能
"""
import json
import hashlib


def to_plain_text(value):
    """
    将各种类型的数据转为字符串
    
    Args:
        value: 任意类型的值
        
    Returns:
        str: 转换后的字符串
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
    确保值符合 Chroma metadata 要求
    
    Args:
        value: 任意类型的值
        
    Returns:
        str/int/float/bool: 符合要求的元数据值
    """
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return value
    return json.dumps(value, ensure_ascii=False)


def make_chroma_id(row, idx):
    """
    生成安全的 Chroma ID
    
    Args:
        row: 数据行字典
        idx: 行索引
        
    Returns:
        str: 生成的 Chroma ID
    """
    raw_id = str(row.get("chunk_id", f"row_{idx}"))
    digest = hashlib.md5(raw_id.encode("utf-8")).hexdigest()
    return f"chunk_{idx}_{digest}"


def build_embedding_text(row):
    """
    构建用于 embedding 的增强文本
    
    Args:
        row: 包含文献信息的字典
        
    Returns:
        str: 用于向量化的增强文本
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
    构建元数据
    
    Args:
        row: 包含文献信息的字典
        idx: 行索引
        
    Returns:
        dict: 元数据字典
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