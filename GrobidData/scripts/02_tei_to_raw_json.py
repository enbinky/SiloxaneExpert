import json
import hashlib
from pathlib import Path
from datetime import datetime
from lxml import etree
from tqdm import tqdm

# 使用脚本所在目录的父目录作为项目根目录
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

TEI_DIR = PROJECT_ROOT / "data" / "tei_3"
PDF_DIR = PROJECT_ROOT / "pdfs"
OUT_DIR = PROJECT_ROOT / "data" / "json_raw"
OUT_DIR.mkdir(parents=True, exist_ok=True)

NS = {"tei": "http://www.tei-c.org/ns/1.0"}

def text_of(node):
    if node is None:
        return ""
    # 如果是属性值或其他非元素类型，直接转换为字符串
    if not hasattr(node, 'itertext'):
        return str(node).strip()
    return " ".join(" ".join(node.itertext()).split())

def first_text(root, xpath):
    nodes = root.xpath(xpath, namespaces=NS)
    if not nodes:
        return ""
    result = nodes[0]
    # 如果是属性值，直接返回字符串
    if not hasattr(result, 'itertext'):
        return str(result).strip()
    return text_of(result)

def all_texts(root, xpath):
    nodes = root.xpath(xpath, namespaces=NS)
    return [text_of(n) for n in nodes if text_of(n)]

def file_hash(path: Path):
    if not path.exists():
        return ""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()

def parse_authors(root):
    authors = []
    author_nodes = root.xpath(
        ".//tei:sourceDesc//tei:analytic/tei:author",
        namespaces=NS
    )

    for i, a in enumerate(author_nodes, start=1):
        forename = text_of(a.find(".//tei:forename", namespaces=NS))
        surname = text_of(a.find(".//tei:surname", namespaces=NS))
        full_name = " ".join([forename, surname]).strip()

        if not full_name:
            full_name = text_of(a)

        authors.append({
            "author_id": f"author_{i:03d}",
            "full_name": full_name,
            "forename": forename,
            "surname": surname,
            "affiliations": []
        })

    return authors

def parse_affiliations(root):
    affs = []
    aff_nodes = root.xpath(".//tei:affiliation", namespaces=NS)

    seen = set()
    for i, aff in enumerate(aff_nodes, start=1):
        txt = text_of(aff)
        if not txt or txt in seen:
            continue
        seen.add(txt)
        affs.append({
            "affiliation_id": f"aff_{len(affs)+1:03d}",
            "text": txt
        })

    return affs

def parse_references(root):
    refs = []
    ref_nodes = root.xpath(".//tei:listBibl/tei:biblStruct", namespaces=NS)

    for i, ref in enumerate(ref_nodes, start=1):
        xml_id = ref.get("{http://www.w3.org/XML/1998/namespace}id") or f"b{i-1}"

        title = first_text(ref, ".//tei:title[@level='a']")
        journal = first_text(ref, ".//tei:title[@level='j']")
        year = first_text(ref, ".//tei:date/@when")
        doi = first_text(ref, ".//tei:idno[@type='DOI']")
        url = first_text(ref, ".//tei:ref[@type='url']")

        authors = []
        author_nodes = ref.xpath(".//tei:author", namespaces=NS)
        for a in author_nodes:
            authors.append(text_of(a))

        raw = text_of(ref)

        refs.append({
            "ref_id": xml_id,
            "raw_reference": raw,
            "title": title,
            "authors": authors,
            "journal": journal,
            "year": year,
            "doi": doi,
            "url": url
        })

    return refs

def parse_abstract(root):
    abs_node = root.find(".//tei:profileDesc/tei:abstract", namespaces=NS)

    if abs_node is None:
        return {
            "text": "",
            "paragraphs": []
        }

    paragraphs = []
    p_nodes = abs_node.xpath(".//tei:p", namespaces=NS)

    for i, p in enumerate(p_nodes, start=1):
        txt = text_of(p)
        if txt:
            paragraphs.append({
                "paragraph_id": f"abs_p_{i:03d}",
                "text": txt
            })

    return {
        "text": " ".join([p["text"] for p in paragraphs]),
        "paragraphs": paragraphs
    }

def extract_citations(p_node):
    citations = []
    refs = p_node.xpath(".//tei:ref[@type='bibr']", namespaces=NS)

    for r in refs:
        target = r.get("target", "")
        citation_text = text_of(r)
        citations.append({
            "target": target.replace("#", ""),
            "text": citation_text
        })

    return citations

def parse_body_sections(root):
    sections = []
    div_nodes = root.xpath(".//tei:text/tei:body/tei:div", namespaces=NS)

    section_count = 0
    para_count = 0

    for div in div_nodes:
        section_count += 1

        title = first_text(div, "./tei:head")
        section_id = div.get("{http://www.w3.org/XML/1998/namespace}id") or f"sec_{section_count:03d}"

        paragraphs = []
        p_nodes = div.xpath(".//tei:p", namespaces=NS)

        for p in p_nodes:
            txt = text_of(p)
            if not txt:
                continue

            para_count += 1
            paragraphs.append({
                "paragraph_id": f"p_{para_count:06d}",
                "text": txt,
                "citations": extract_citations(p),
                "page": None,
                "bbox": None
            })

        sections.append({
            "section_id": section_id,
            "section_title": title,
            "section_type": "",
            "level": 1,
            "paragraphs": paragraphs,
            "subsections": []
        })

    return sections

def parse_figures(root):
    figures = []
    fig_nodes = root.xpath(".//tei:figure", namespaces=NS)

    for i, fig in enumerate(fig_nodes, start=1):
        xml_id = fig.get("{http://www.w3.org/XML/1998/namespace}id") or f"fig_{i:03d}"
        label = first_text(fig, "./tei:label")
        caption = first_text(fig, "./tei:figDesc")

        if not caption:
            caption = first_text(fig, "./tei:head")

        figures.append({
            "figure_id": xml_id,
            "label": label,
            "caption": caption,
            "mentioned_in_sections": [],
            "page": None,
            "bbox": None
        })

    return figures

def parse_tables(root):
    tables = []
    table_nodes = root.xpath(".//tei:figure[@type='table']", namespaces=NS)

    for i, tab in enumerate(table_nodes, start=1):
        xml_id = tab.get("{http://www.w3.org/XML/1998/namespace}id") or f"tab_{i:03d}"
        label = first_text(tab, "./tei:label")
        caption = first_text(tab, "./tei:figDesc") or first_text(tab, "./tei:head")
        table_text = text_of(tab)

        tables.append({
            "table_id": xml_id,
            "label": label,
            "caption": caption,
            "table_text": table_text,
            "mentioned_in_sections": [],
            "page": None,
            "bbox": None
        })

    return tables

def parse_formulas(root):
    formulas = []
    formula_nodes = root.xpath(".//tei:formula", namespaces=NS)

    for i, f in enumerate(formula_nodes, start=1):
        xml_id = f.get("{http://www.w3.org/XML/1998/namespace}id") or f"eq_{i:03d}"
        txt = text_of(f)

        formulas.append({
            "formula_id": xml_id,
            "text": txt,
            "latex": "",
            "section_id": "",
            "page": None
        })

    return formulas

def normalize_year(year):
    if not year:
        return None
    try:
        return int(str(year)[:4])
    except Exception:
        return None

def build_quality_report(article):
    warnings = []

    if not article["metadata"]["title"]:
        warnings.append("missing_title")
    if not article["abstract"]["text"]:
        warnings.append("missing_abstract")
    if len(article["body"]) == 0:
        warnings.append("missing_body_sections")
    if len(article["references"]) == 0:
        warnings.append("missing_references")

    num_paragraphs = sum(len(sec["paragraphs"]) for sec in article["body"])

    return {
        "has_title": bool(article["metadata"]["title"]),
        "has_abstract": bool(article["abstract"]["text"]),
        "num_sections": len(article["body"]),
        "num_paragraphs": num_paragraphs,
        "num_references": len(article["references"]),
        "num_figures": len(article["figures"]),
        "num_tables": len(article["tables"]),
        "warnings": warnings
    }

def parse_tei(tei_path: Path):
    parser = etree.XMLParser(recover=True, huge_tree=True)
    root = etree.parse(str(tei_path), parser).getroot()

    paper_id = tei_path.stem.replace(".tei", "")
    pdf_path = PDF_DIR / f"{paper_id}.pdf"

    title = first_text(root, ".//tei:titleStmt/tei:title")
    journal = first_text(root, ".//tei:monogr/tei:title[@level='j']")
    doi = first_text(root, ".//tei:idno[@type='DOI']")
    year_raw = first_text(root, ".//tei:publicationStmt/tei:date/@when")
    if not year_raw:
        year_raw = first_text(root, ".//tei:monogr//tei:date/@when")

    article = {
        "schema_version": "1.0",
        "paper_id": paper_id,
        "source": {
            "pdf_path": str(pdf_path),
            "tei_path": str(tei_path),
            "file_name": pdf_path.name,
            "file_hash": file_hash(pdf_path),
            "parse_engine": "grobid",
            "parse_time": datetime.now().isoformat(timespec="seconds")
        },
        "metadata": {
            "title": title,
            "authors": parse_authors(root),
            "affiliations": parse_affiliations(root),
            "corresponding_authors": [],
            "journal": journal,
            "year": normalize_year(year_raw),
            "volume": first_text(root, ".//tei:biblScope[@unit='volume']"),
            "issue": first_text(root, ".//tei:biblScope[@unit='issue']"),
            "pages": first_text(root, ".//tei:biblScope[@unit='page']"),
            "doi": doi,
            "language": root.get("{http://www.w3.org/XML/1998/namespace}lang", ""),
            "keywords": all_texts(root, ".//tei:keywords//tei:term")
        },
        "abstract": parse_abstract(root),
        "body": parse_body_sections(root),
        "figures": parse_figures(root),
        "tables": parse_tables(root),
        "formulas": parse_formulas(root),
        "references": parse_references(root),
        "derived": {
            "normalized_section_types": [],
            "research_topics": [],
            "methods": [],
            "chemicals": [],
            "organisms": [],
            "environmental_matrices": [],
            "pollutant_classes": [],
            "ml_ready_chunks": []
        },
        "quality_report": {}
    }

    article["quality_report"] = build_quality_report(article)
    return article

def main():
    print(f"当前工作目录: {Path.cwd()}")
    print(f"TEI 目录: {TEI_DIR.absolute()}")
    print(f"TEI 目录是否存在: {TEI_DIR.exists()}")

    tei_files = sorted(TEI_DIR.glob("*.tei.xml"))

    print(f"找到的 TEI 文件数量: {len(tei_files)}")
    if tei_files:
        print(f"第一个文件: {tei_files[0].name}")
    if not tei_files:
        print("No TEI files found in data/tei/")
        return

    for tei_path in tqdm(tei_files, desc="TEI -> raw JSON"):
        try:
            article = parse_tei(tei_path)
            out_path = OUT_DIR / f"{article['paper_id']}.raw.json"
            out_path.write_text(
                json.dumps(article, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
        except Exception as e:
            print(f"[ERROR] {tei_path.name}: {e}")


if __name__ == "__main__":
    main()