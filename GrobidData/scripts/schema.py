from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class Paragraph(BaseModel):
    paragraph_id: str
    text: str
    citations: List[Dict[str, Any]] = []
    page: Optional[int] = None
    bbox: Optional[Any] = None


class Section(BaseModel):
    section_id: str
    section_title: str = ""
    section_type: str = ""
    level: int = 1
    paragraphs: List[Paragraph] = []
    subsections: List[Dict[str, Any]] = []


class Metadata(BaseModel):
    title: str = ""
    authors: List[Dict[str, Any]] = []
    affiliations: List[Dict[str, Any]] = []
    corresponding_authors: List[Dict[str, Any]] = []
    journal: str = ""
    year: Optional[int] = None
    volume: str = ""
    issue: str = ""
    pages: str = ""
    doi: str = ""
    language: str = ""
    keywords: List[str] = []


class ArticleJSON(BaseModel):
    schema_version: str = "1.0"
    paper_id: str
    source: Dict[str, Any]
    metadata: Metadata
    abstract: Dict[str, Any]
    body: List[Section]
    figures: List[Dict[str, Any]] = []
    tables: List[Dict[str, Any]] = []
    formulas: List[Dict[str, Any]] = []
    references: List[Dict[str, Any]] = []
    derived: Dict[str, Any] = {}
    quality_report: Dict[str, Any] = {}