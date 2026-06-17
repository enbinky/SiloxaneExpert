# 文件功能介绍
## 01_grobid_pdf_to_tei.py
该脚本是一个基于多进程并行处理的 PDF 转 TEI XML 工具，通过调用本地 GROBID 服务（localhost:8070）将 pdfs 目录下的学术论文 PDF 批量转换为结构化的 TEI 格式并保存至 data/tei 目录，具备智能跳过已处理文件、自动重试机制以及实时进度显示功能，旨在高效完成学术文献的结构化解析任务。
## 02_tei_to_raw_json.py
该脚本是一个 TEI XML 到原始 JSON 的转换工具，通过解析 data/tei 目录下的 TEI 格式文献文件，提取标题、作者、机构、摘要、正文段落、图表、公式及参考文献等结构化信息，并生成包含元数据、质量报告和来源信息的标准化 JSON 文件保存至 data/json_raw 目录，为后续的数据清洗和机器学习任务提供基础数据支撑。
## schema.py
该脚本定义了基于 Pydantic 的数据模型，用于规范学术文献 JSON 数据的结构，包含段落（Paragraph）、章节（Section）、元数据（Metadata）及完整文章（ArticleJSON）等核心类，确保从 TEI 转换后的原始 JSON 数据具备统一的字段类型、必填项约束和嵌套结构，为后续的数据验证、清洗及机器学习处理提供标准化的数据接口支持。
## 03_langchain_clean_json.py
该脚本是一个 JSON 数据清洗和标准化工具，读取 data/json_raw 目录下的原始文献 JSON 文件，通过 Pydantic 模型进行结构校验，规范化文本空格、推断章节类型（如引言、方法、结果等），并补充质量控制警告信息，最终将清洗后的完整文献数据保存至 data/json_clean 目录，为后续的机器学习任务提供高质量的结构化数据。
## 04_make_jsonl.py
该脚本是一个 JSONL 格式转换工具，读取 data/json_clean 目录下的清洗后文献 JSON 文件，将其拆分为四种不同粒度的 JSONL 格式数据：RAG 检索块（包含摘要和段落）、章节级数据、段落级数据以及参考文献数据，分别保存至 data/jsonl 目录下的对应文件，为后续的 RAG（检索增强生成）系统、语义搜索和机器学习训练提供标准化的行式 JSON 数据支持。
## fail_3
一共失败了13份文件，基本都是日本的扫描件。
暂时不使用OCR。日后可以继续开发。

# GrobidData
## ProjectTree
GrobidData/
├── pdfs/
│   └── paper_001.pdf
├── data/
│   ├── tei_3/
│   │   └── paper_001.tei.xml
│   ├── json_raw/
│   │   └── paper_001.raw.json
│   ├── json_clean/
│   │   └── paper_001.full.json
│   └── jsonl/
│       ├── rag_chunks.jsonl
│       ├── sections.jsonl
│       ├── paragraphs.jsonl
│       └── references.jsonl
└── scripts/
    ├── fail_3/
    ├── 01_grobid_pdf_to_tei.
    ├── 02_tei_to_raw_json.py
    ├── 03_langchain_clean_json.py
    ├── 04_make_jsonl.py
    └── schema.py

## 运行顺序
```bash
# 1. 启动 GROBID
docker run -t --rm -p 8070:8070 grobid/grobid:0.9.0
# 2. 检查服务
curl http://localhost:8070/api/isalive
## 返回 true → GROBID 服务部署成功，可以正常使用！
# 3. PDF -> TEI
python scripts/01_grobid_pdf_to_tei.py
# 4. TEI -> raw JSON
python scripts/02_tei_to_raw_json.py
# 5. raw JSON -> clean full JSON
python scripts/03_langchain_clean_json.py
# 6. full JSON -> JSONL
python scripts/04_make_jsonl.py
```
我们会得到：
```bash
data/json_clean/每篇文献.json
data/jsonl/rag_chunks.jsonl
data/jsonl/sections.jsonl
data/jsonl/paragraphs.jsonl
data/jsonl/references.jsonl
```