"""Shared text loading for the cv-job-match scripts.

Reads .txt, .md, .json, .docx and .pdf into plain text. No network access.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path


def _flatten_json(node) -> list[str]:
    out: list[str] = []
    if isinstance(node, str):
        out.append(node)
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        out.append(str(node))
    elif isinstance(node, list):
        for item in node:
            out.extend(_flatten_json(item))
    elif isinstance(node, dict):
        for value in node.values():
            out.extend(_flatten_json(value))
    return out


def docx_body_text(path: Path) -> str:
    """Body paragraphs and table cells in document order, the way a parser reads them."""
    try:
        import docx  # python-docx
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError:
        sys.exit("python-docx is required for .docx files: pip install python-docx")
    document = docx.Document(str(path))
    lines: list[str] = []
    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            lines.append(Paragraph(child, document).text)
        elif tag == "tbl":
            for row in Table(child, document).rows:
                for cell in row.cells:
                    lines.append(cell.text)
    return "\n".join(lines)


def pdf_text(path: Path, layout: bool = False) -> str:
    if shutil.which("pdftotext"):
        args = ["pdftotext", "-enc", "UTF-8"]
        if layout:
            args.append("-layout")
        args += [str(path), "-"]
        done = subprocess.run(args, capture_output=True, text=True)
        if done.returncode == 0:
            return done.stdout
    try:
        from pypdf import PdfReader
    except ImportError:
        sys.exit("Reading PDFs needs poppler (pdftotext) or pypdf: pip install pypdf")
    reader = PdfReader(str(path))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def read_text(path_like) -> str:
    path = Path(path_like).expanduser()
    if not path.is_file():
        sys.exit(f"File not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return docx_body_text(path)
    if suffix == ".pdf":
        return pdf_text(path)
    raw = path.read_text(encoding="utf-8", errors="replace")
    if suffix == ".json":
        try:
            return "\n".join(_flatten_json(json.loads(raw)))
        except json.JSONDecodeError:
            return raw
    return raw
