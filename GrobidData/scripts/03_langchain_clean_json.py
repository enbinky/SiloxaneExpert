import json
import re
from pathlib import Path
from tqdm import tqdm

from schema import ArticleJSON

RAW_DIR = Path("data/json_raw")
CLEAN_DIR = Path("data/json_clean")
CLEAN_DIR.mkdir(parents=True, exist_ok=True)


SECTION_RULES = [
    ("abstract", ["abstract"]),
    ("introduction", ["introduction", "background"]),
    ("methods", [
        "method", "methods", "materials and methods",
        "experimental", "experiment", "sample collection",
        "analytical method", "instrumentation"
    ]),
    ("results", ["results", "result"]),
    ("discussion", ["discussion"]),
    ("results_discussion", ["results and discussion", "result and discussion"]),
    ("conclusion", ["conclusion", "conclusions", "summary"]),
    ("references", ["references"]),
    ("supplementary", ["supplementary", "supporting information"])
]


def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def infer_section_type(title: str) -> str:
    t = normalize_space(title).lower()

    if not t:
        return "unknown"

    # 去掉编号，如 1. Introduction
    t = re.sub(r"^\d+(\.\d+)*\s*", "", t).strip()
    t = re.sub(r"^[ivxlcdm]+\.\s*", "", t).strip()

    for sec_type, keys in SECTION_RULES:
        for k in keys:
            if k in t:
                return sec_type

    return "other"


def clean_article(article: dict) -> dict:
    # Pydantic 基础校验
    ArticleJSON(**article)

    # 清洗 metadata
    article["metadata"]["title"] = normalize_space(article["metadata"].get("title", ""))
    article["metadata"]["journal"] = normalize_space(article["metadata"].get("journal", ""))
    article["metadata"]["doi"] = normalize_space(article["metadata"].get("doi", ""))

    # 清洗 abstract
    article["abstract"]["text"] = normalize_space(article["abstract"].get("text", ""))

    # 清洗正文
    normalized_section_types = []

    for sec in article["body"]:
        sec["section_title"] = normalize_space(sec.get("section_title", ""))
        sec["section_type"] = infer_section_type(sec["section_title"])
        normalized_section_types.append(sec["section_type"])

        for p in sec.get("paragraphs", []):
            p["text"] = normalize_space(p.get("text", ""))

    article["derived"]["normalized_section_types"] = sorted(list(set(normalized_section_types)))

    # 更新质量控制
    warnings = article.get("quality_report", {}).get("warnings", [])
    if "methods" not in normalized_section_types:
        warnings.append("methods_section_not_detected")
    if "introduction" not in normalized_section_types:
        warnings.append("introduction_section_not_detected")

    article["quality_report"]["warnings"] = sorted(list(set(warnings)))

    return article


def main():
    files = sorted(RAW_DIR.glob("*.raw.json"))

    if not files:
        print("No raw JSON files found in data/json_raw/")
        return

    for path in tqdm(files, desc="Clean JSON"):
        try:
            article = json.loads(path.read_text(encoding="utf-8"))
            clean = clean_article(article)

            out_path = CLEAN_DIR / f"{clean['paper_id']}.full.json"
            out_path.write_text(
                json.dumps(clean, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )

        except Exception as e:
            print(f"[ERROR] {path.name}: {e}")


if __name__ == "__main__":
    main()