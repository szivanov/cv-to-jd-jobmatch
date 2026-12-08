#!/usr/bin/env python3
"""Render a CV from structured JSON into a single-column, parser-safe .docx.

The layout is fixed on purpose: one column, real heading styles, real bullet
lists, contact details in the body, no tables, text boxes, headers, footers,
images or icons. Formatting then cannot be the reason a CV fails to parse.

Usage:
  python scripts/render_docx.py cv.json -o Firstname_Lastname_Resume_Company.docx
      [--page a4|letter] [--font Calibri] [--size 10.5] [--margin 0.75]

Input: see examples/sample_cv.json. Sections are rendered in "section_order"
(default: summary, experience, skills, certifications, education, languages).
For a CV in another language, set "section_titles", for example
{"summary": "Profil", "experience": "Berufserfahrung", "skills": "Kenntnisse",
 "education": "Ausbildung", "languages": "Sprachen"}.
Any other key listed there is rendered from "extra_sections".

After rendering, run check_parse.py on the result.
Requires: pip install python-docx
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor
except ImportError:
    sys.exit("python-docx is required: pip install python-docx")

DEFAULT_ORDER = ["summary", "experience", "skills", "certifications", "education", "languages"]
TITLES = {
    "summary": "Professional Summary",
    "experience": "Experience",
    "skills": "Skills",
    "certifications": "Certifications",
    "education": "Education",
    "languages": "Languages",
    "projects": "Projects",
}
BLACK = RGBColor(0, 0, 0)


def set_font(style, font: str, size: float, bold: bool | None = None) -> None:
    style.font.name = font
    style.font.size = Pt(size)
    style.font.color.rgb = BLACK
    if bold is not None:
        style.font.bold = bold
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), font)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]


def plain_bullet(doc, font: str) -> None:
    """Use a real Unicode bullet in the body font.

    Word's default bullet is a Symbol-font glyph. Exported to PDF it becomes a
    private-use character, which shows up as junk in extracted text.
    """
    numbering = doc.part.numbering_part.element
    for lvl in numbering.iter(qn("w:lvl")):
        pstyle = lvl.find(qn("w:pStyle"))
        if pstyle is None or pstyle.get(qn("w:val")) != "ListBullet":
            continue
        text = lvl.find(qn("w:lvlText"))
        if text is not None:
            text.set(qn("w:val"), "\u2022")
        rpr = lvl.find(qn("w:rPr"))
        if rpr is not None:
            lvl.remove(rpr)
        rpr = OxmlElement("w:rPr")
        rfonts = OxmlElement("w:rFonts")
        for attr in ("w:ascii", "w:hAnsi", "w:cs"):
            rfonts.set(qn(attr), font)
        rpr.append(rfonts)
        lvl.append(rpr)


def bottom_border(paragraph) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "000000")
    borders.append(bottom)
    ppr.append(borders)


def spacing(paragraph, before: float = 0, after: float = 0, keep_next: bool = False) -> None:
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(before)
    fmt.space_after = Pt(after)
    fmt.keep_with_next = keep_next


def as_text(value) -> str:
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v).strip() for v in value if str(v).strip())
    return str(value or "").strip()


def build(data: dict, page: str, font: str, size: float, margin: float) -> Document:
    doc = Document()
    section = doc.sections[0]
    if page == "letter":
        section.page_width, section.page_height = Inches(8.5), Inches(11)
    else:
        section.page_width, section.page_height = Inches(8.27), Inches(11.69)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, side, Inches(margin))

    set_font(doc.styles["Normal"], font, size)
    doc.styles["Normal"].paragraph_format.space_after = Pt(0)
    doc.styles["Normal"].paragraph_format.line_spacing = 1.0
    set_font(doc.styles["List Bullet"], font, size)
    set_font(doc.styles["Heading 1"], font, size + 1.5, bold=True)
    set_font(doc.styles["Heading 2"], font, size + 0.5, bold=True)
    for name in ("Heading 1", "Heading 2"):
        doc.styles[name].font.italic = False
    plain_bullet(doc, font)

    titles = dict(TITLES)
    titles.update({str(k).lower(): str(v) for k, v in (data.get("section_titles") or {}).items()})

    name = as_text(data.get("name"))
    if not name:
        sys.exit('The JSON needs a "name".')
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(name)
    run.bold = True
    run.font.size = Pt(size + 7.5)
    spacing(p, after=2)

    headline = as_text(data.get("headline"))
    if headline:
        p = doc.add_paragraph(headline)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        spacing(p, after=2)

    contact = data.get("contact")
    contact_line = " | ".join(str(c).strip() for c in contact if str(c).strip()) if isinstance(contact, list) else as_text(contact)
    if contact_line:
        p = doc.add_paragraph(contact_line)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        spacing(p, after=4)

    def heading(text: str) -> None:
        h = doc.add_paragraph(text.upper(), style="Heading 1")
        spacing(h, before=9, after=3, keep_next=True)
        bottom_border(h)

    def bullets(items) -> None:
        for item in items or []:
            if str(item).strip():
                b = doc.add_paragraph(str(item).strip(), style="List Bullet")
                spacing(b, after=2)

    def meta_line(parts) -> None:
        text = " | ".join(as_text(x) for x in parts if as_text(x))
        if text:
            m = doc.add_paragraph()
            m.add_run(text).italic = True
            spacing(m, after=2, keep_next=True)

    def render_summary() -> None:
        text = data.get("summary")
        if not text:
            return
        heading(titles["summary"])
        for para in ([text] if isinstance(text, str) else text):
            spacing(doc.add_paragraph(str(para).strip()), after=3)

    def render_experience() -> None:
        roles = data.get("experience") or []
        if not roles:
            return
        heading(titles["experience"])
        for role in roles:
            t = doc.add_paragraph(as_text(role.get("title")), style="Heading 2")
            spacing(t, before=6, after=0, keep_next=True)
            meta_line([role.get("company"), role.get("location"), role.get("dates")])
            if role.get("note"):
                spacing(doc.add_paragraph(as_text(role["note"])), after=2)
            bullets(role.get("bullets"))

    def render_skills() -> None:
        groups = data.get("skills") or []
        if not groups:
            return
        heading(titles["skills"])
        if isinstance(groups, dict):
            groups = [{"label": k, "items": v} for k, v in groups.items()]
        for group in groups:
            p = doc.add_paragraph()
            if isinstance(group, dict):
                label = as_text(group.get("label"))
                if label:
                    p.add_run(label + ": ").bold = True
                p.add_run(as_text(group.get("items") or group.get("text")))
            else:
                p.add_run(as_text(group))
            spacing(p, after=2)

    def render_lines(key: str) -> None:
        items = data.get(key) or []
        if not items:
            return
        heading(titles.get(key, key.replace("_", " ").title()))
        if isinstance(items, str):
            items = [items]
        if all(isinstance(i, str) for i in items) and key in ("certifications", "languages"):
            spacing(doc.add_paragraph(" | ".join(i.strip() for i in items if i.strip())), after=2)
        else:
            for item in items:
                spacing(doc.add_paragraph(as_text(item)), after=2)

    def render_education() -> None:
        entries = data.get("education") or []
        if not entries:
            return
        heading(titles["education"])
        for entry in entries:
            if isinstance(entry, str):
                spacing(doc.add_paragraph(entry), after=2)
                continue
            p = doc.add_paragraph()
            p.add_run(as_text(entry.get("degree"))).bold = True
            spacing(p, before=3, after=0, keep_next=True)
            meta_line([entry.get("school"), entry.get("location"), entry.get("dates")])
            details = entry.get("details")
            if isinstance(details, list):
                bullets(details)
            elif details:
                spacing(doc.add_paragraph(as_text(details)), after=2)

    def render_extra(key: str) -> None:
        extras = data.get("extra_sections") or []
        if isinstance(extras, dict):
            extras = [{"key": k, **v} if isinstance(v, dict) else {"key": k, "heading": k, "lines": v} for k, v in extras.items()]
        for block in extras:
            block_key = str(block.get("key") or block.get("heading", "")).lower().replace(" ", "_")
            if block_key != key:
                continue
            heading(as_text(block.get("heading") or key.replace("_", " ").title()))
            for line in block.get("lines") or []:
                spacing(doc.add_paragraph(as_text(line)), after=2)
            bullets(block.get("bullets"))

    renderers = {
        "summary": render_summary,
        "experience": render_experience,
        "skills": render_skills,
        "education": render_education,
        "certifications": lambda: render_lines("certifications"),
        "languages": lambda: render_lines("languages"),
    }
    for key in data.get("section_order") or DEFAULT_ORDER:
        key = str(key).lower()
        if key in renderers:
            renderers[key]()
        elif key in data and key != "extra_sections":
            render_lines(key)
        else:
            render_extra(key)

    zoom = doc.settings.element.find(qn("w:zoom"))
    if zoom is not None and zoom.get(qn("w:percent")) is None:
        zoom.set(qn("w:percent"), "100")

    props = doc.core_properties
    props.author = name
    props.title = f"{name} - Resume"
    props.comments = ""
    return doc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="CV content as JSON")
    ap.add_argument("-o", "--output", required=True, help="path of the .docx to write")
    ap.add_argument("--page", choices=["a4", "letter"], default="a4")
    ap.add_argument("--font", default="Calibri")
    ap.add_argument("--size", type=float, default=10.5, help="body size in points (10 to 12)")
    ap.add_argument("--margin", type=float, default=0.75, help="page margins in inches")
    args = ap.parse_args()

    if not 10 <= args.size <= 12:
        sys.exit("Body size must be between 10 and 12 points. To fit a page limit, cut content.")
    data = json.loads(Path(args.input).expanduser().read_text(encoding="utf-8"))
    page = str(data.get("page") or args.page).lower()
    doc = build(data, page, args.font, args.size, args.margin)
    out = Path(args.output).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    print(f"Wrote {out}")
    print(f"Next: python {Path(__file__).with_name('check_parse.py')} {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
