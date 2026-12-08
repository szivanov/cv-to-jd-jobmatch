#!/usr/bin/env python3
"""Parse check for a finished CV file (.docx or .pdf).

Extracts the text the way resume parsers do (linear, body only) and checks the
things that make a CV unreadable to an ATS or unfindable in a recruiter search.

Usage:
  python scripts/check_parse.py cv.docx [--dump] [--max-pages 2] [--json]

  --dump       print the extracted plain text (read it: it is what the parser sees)
  --max-pages  page limit to enforce (default 2). Page count needs a PDF, or
               LibreOffice (soffice) to render a .docx.

Exit code 1 when any FAIL is found. WARN items need a human look.

Headings are recognised in English, German, French, Spanish, Italian, Dutch,
Portuguese and Serbian. Month names are recognised in English and German; in
other languages use MM/YYYY dates.

Parsers differ between vendors, so a pass here means "nothing known to break
parsing was found", not "every ATS will read this perfectly".
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _textio import docx_body_text, pdf_text  # noqa: E402

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
MONTH = (r"(?:Jan(?:uary|uar)?|Feb(?:ruary|ruar)?|Mar(?:ch)?|März|Apr(?:il)?|May|Mai|Jun(?:e|i)?|Jul(?:y|i)?|Aug(?:ust)?|"
         r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Okt(?:ober)?|Nov(?:ember)?|Dec(?:ember)?|Dez(?:ember)?)")
SEP = r"\s*(?:-|–|—|to|until|through|bis)\s*"
END = rf"(?:Present|Current|Now|Today|heute|{MONTH}\.?\s+\d{{4}}|\d{{1,2}}/\d{{4}}|\d{{4}})"
DATE_RANGE = re.compile(rf"\b({MONTH}\.?\s+\d{{4}}|\d{{1,2}}/\d{{4}}|\d{{4}}){SEP}({END})\b", re.I)
SPLIT_WORD = re.compile(r"(?:\b[A-Za-z]\s){4,}[A-Za-z]\b")
SECTION_NAMES = {
    "summary": ["professional summary", "summary", "profile", "executive summary", "about",
                "profil", "kurzprofil", "berufsprofil", "zusammenfassung", "profil professionnel", "résumé",
                "perfil", "perfil profesional", "resumen", "profilo", "profiel", "sažetak", "resumo"],
    "experience": ["professional experience", "work experience", "experience", "employment history", "employment",
                   "berufserfahrung", "beruflicher werdegang", "berufliche erfahrung",
                   "expérience professionnelle", "expérience", "experiencia profesional", "experiencia laboral",
                   "experiencia", "esperienza professionale", "esperienze professionali", "werkervaring",
                   "radno iskustvo", "iskustvo", "experiência profissional"],
    "skills": ["core skills", "technical skills", "key skills", "skills", "core competencies",
               "kenntnisse", "fähigkeiten", "kenntnisse und fähigkeiten", "kompetenzen", "compétences",
               "habilidades", "competencias", "competenze", "vaardigheden", "veštine", "vještine", "competências"],
    "education": ["education", "education and training", "academic background",
                  "ausbildung", "bildung", "bildungsweg", "studium", "formation", "éducation", "educación",
                  "formación", "formación académica", "istruzione", "formazione", "opleiding", "obrazovanje",
                  "educação", "formação"],
}
SAFE_PUNCT = set("•·–—‘’“”…€£°×→±§©®™ ")


def date_style(token: str) -> str:
    t = token.strip()
    if re.fullmatch(r"\d{4}", t):
        return "YYYY"
    if re.fullmatch(r"\d{1,2}/\d{4}", t):
        return "MM/YYYY"
    if re.match(r"[A-Za-z]{3}\.?\s", t) and len(t.split()[0].rstrip(".")) == 3 and t.split()[0].rstrip(".").lower() != "may":
        return "Mon YYYY"
    if re.match(r"[A-Za-z]+\s", t):
        return "Month YYYY"
    return "other"


def year_of(token: str) -> int:
    if re.search(r"present|current|now|today|heute", token, re.I):
        return 9999
    m = re.search(r"\d{4}", token)
    return int(m.group(0)) if m else 0


def inspect_docx(path: Path) -> dict:
    info = {"tables": 0, "text_boxes": 0, "images": 0, "columns": 1, "header_footer_text": "", "fonts": set()}
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        doc = z.read("word/document.xml").decode("utf-8", "replace")
        info["tables"] = len(re.findall(r"<w:tbl[ >]", doc))
        info["text_boxes"] = len(re.findall(r"<w:txbxContent", doc))
        info["images"] = len(re.findall(r"<w:drawing|<w:pict", doc))
        for num in re.findall(r'<w:cols[^>]*w:num="(\d+)"', doc):
            info["columns"] = max(info["columns"], int(num))
        info["fonts"] = set(re.findall(r'w:ascii="([^"]+)"', doc))
        hf = []
        for name in names:
            if re.match(r"word/(header|footer)\d*\.xml", name):
                xml = z.read(name).decode("utf-8", "replace")
                hf.append(" ".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml)))
        info["header_footer_text"] = " ".join(t for t in hf if t.strip())
    return info


def page_count(path: Path) -> int | None:
    pdf = path
    tmp = None
    if path.suffix.lower() == ".docx":
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if not soffice:
            return None
        tmp = tempfile.mkdtemp(prefix="cvparse_")
        subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(path)],
                       capture_output=True, text=True, timeout=180)
        pdf = Path(tmp) / (path.stem + ".pdf")
        if not pdf.exists():
            return None
    try:
        if shutil.which("pdfinfo"):
            out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
            m = re.search(r"Pages:\s+(\d+)", out)
            if m:
                return int(m.group(1))
        from pypdf import PdfReader
        return len(PdfReader(str(pdf)).pages)
    except Exception:
        return None
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def find_sections(lines: list[str]) -> dict[str, int]:
    found: dict[str, int] = {}
    for i, line in enumerate(lines):
        key = re.sub(r"[^\w ]|\d", "", line.lower()).strip()
        if not key or len(key) > 40:
            continue
        for section, names in SECTION_NAMES.items():
            if section not in found and key in names:
                found[section] = i
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--dump", action="store_true")
    ap.add_argument("--max-pages", type=int, default=2)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    path = Path(args.file).expanduser()
    if not path.is_file():
        sys.exit(f"File not found: {path}")
    kind = path.suffix.lower()
    if kind not in (".docx", ".pdf"):
        sys.exit("Give a .docx or .pdf file (the file that will be submitted).")

    results: list[tuple[str, str, str]] = []

    def add(level: str, name: str, detail: str = "") -> None:
        results.append((level, name, detail))

    structure = None
    if kind == ".docx":
        text = docx_body_text(path)
        structure = inspect_docx(path)
    else:
        text = pdf_text(path)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    words = re.findall(r"\b\w+\b", text)

    # 1. text layer
    if len(words) < 80:
        add("FAIL", "Text can be extracted", f"only {len(words)} words found. A scanned or image-only file gives the parser nothing.")
        lines = lines or [""]
    else:
        add("PASS", "Text can be extracted", f"{len(words)} words")

    # 2. layout hazards
    if structure:
        if structure["tables"]:
            add("FAIL", "No tables", f"{structure['tables']} table(s). Cells are often read out of order or dropped.")
        else:
            add("PASS", "No tables")
        if structure["text_boxes"]:
            add("FAIL", "No text boxes", f"{structure['text_boxes']} text box(es). Their content is frequently skipped.")
        else:
            add("PASS", "No text boxes")
        if structure["columns"] > 1:
            add("FAIL", "Single column", f"{structure['columns']} columns set in the page layout.")
        else:
            add("PASS", "Single column")
        if structure["images"]:
            add("WARN", "No images or graphics", f"{structure['images']} drawing(s). Fine if decorative, never for text.")
        else:
            add("PASS", "No images or graphics")
        hf = structure["header_footer_text"]
        if EMAIL.search(hf) or PHONE.search(hf):
            add("FAIL", "Contact details in the body", "email or phone sits in a header or footer, which many parsers skip.")
        elif hf.strip():
            add("WARN", "Header and footer are empty", f"text found there: «{hf[:60]}»")
        else:
            add("PASS", "Header and footer are empty")
    else:
        layout = pdf_text(path, layout=True)
        body = [ln for ln in layout.splitlines() if ln.strip()]
        gapped = [ln for ln in body if re.search(r"\S {6,}\S", ln.strip())]
        ratio = len(gapped) / max(1, len(body))
        if ratio > 0.30:
            add("WARN", "Single column", f"{ratio:.0%} of lines have wide internal gaps. Looks like columns or a table. Read the --dump output for order.")
        else:
            add("PASS", "Single column", "no column pattern seen")

    # 3. contact
    top = "\n".join(lines[:8])
    whole = "\n".join(lines)
    if EMAIL.search(top):
        add("PASS", "Email near the top")
    elif EMAIL.search(whole):
        add("WARN", "Email near the top", "email found, but not in the first lines.")
    else:
        add("FAIL", "Email near the top", "no email address in the extracted text.")
    if PHONE.search(top):
        add("PASS", "Phone near the top")
    else:
        add("WARN", "Phone near the top", "no phone number in the first lines (fine if left out on purpose).")
    if re.search(r"linkedin\.com/\S+", whole, re.I):
        add("PASS", "LinkedIn URL as visible text")
    else:
        add("WARN", "LinkedIn URL as visible text", "no linkedin.com/... text found. A linked word alone is lost by parsers.")

    # 4. sections
    sections = find_sections(lines)
    for needed in ("experience", "education"):
        if needed in sections:
            add("PASS", f"Standard heading: {needed.title()}")
        else:
            add("FAIL", f"Standard heading: {needed.title()}", "not found as its own line. Use the plain standard name.")
    for nice in ("summary", "skills"):
        if nice in sections:
            add("PASS", f"Standard heading: {nice.title()}")
        else:
            add("WARN", f"Standard heading: {nice.title()}", "not found as its own line.")

    # 5. dates
    start = sections.get("experience", 0)
    later = [i for name, i in sections.items() if i > start]
    stop = min(later) if later else len(lines)
    exp_lines = lines[start:stop] if "experience" in sections else lines
    ranges = [m for ln in exp_lines for m in DATE_RANGE.finditer(ln)]
    if not ranges:
        add("FAIL", "Date ranges in Experience", "none recognised. Use a form like 'March 2021 to Present' or '03/2021 - 06/2024'.")
    else:
        add("PASS", "Date ranges in Experience", f"{len(ranges)} found")
        styles = {date_style(m.group(1)) for m in ranges} | {date_style(m.group(2)) for m in ranges if year_of(m.group(2)) != 9999}
        if len(styles) > 1:
            add("WARN", "One date format", "mixed: " + ", ".join(sorted(styles)))
        else:
            add("PASS", "One date format", ", ".join(styles))
        ends = [year_of(m.group(2)) for m in ranges]
        starts = [year_of(m.group(1)) for m in ranges]
        ordered = all((ends[i], starts[i]) >= (ends[i + 1], starts[i + 1]) for i in range(len(ends) - 1))
        if ordered:
            add("PASS", "Reverse chronological order")
        else:
            add("WARN", "Reverse chronological order", "roles do not run newest to oldest (ignore if two ranges belong to one role).")

    # 6. text damage
    broken = SPLIT_WORD.findall(whole)
    if broken:
        add("FAIL", "No letter-spaced or split words", f"e.g. «{broken[0].strip()}». Searches for the real word will miss it.")
    else:
        add("PASS", "No letter-spaced or split words")
    odd = sorted({c for c in whole if ord(c) > 126 and not c.isalpha() and not c.isdigit() and c not in SAFE_PUNCT and not c.isspace()})
    private = [c for c in odd if 0xE000 <= ord(c) <= 0xF8FF or ord(c) == 0xFFFD]
    inline = [c for c in private if any(c in ln[1:] for ln in lines)]
    if inline:
        add("FAIL", "No icon-font or unreadable characters", f"{len(inline)} kind(s) found inside lines. Icons from icon fonts turn into garbage.")
    elif private:
        add("WARN", "Bullets are plain characters", "bullet glyphs come from a symbol font and extract as unreadable characters. Use a plain round bullet.")
    elif odd:
        add("WARN", "No unusual symbols", "found: " + " ".join(odd[:12]))
    else:
        add("PASS", "No unusual symbols")

    # 7. length
    pages = page_count(path)
    if pages is None:
        add("WARN", f"At most {args.max_pages} page(s)", "could not count pages (needs LibreOffice for .docx).")
    elif pages > args.max_pages:
        add("FAIL", f"At most {args.max_pages} page(s)", f"{pages} pages")
    else:
        add("PASS", f"At most {args.max_pages} page(s)", f"{pages} page(s)")
    if len(words) > 1100:
        add("WARN", "Length", f"{len(words)} words is long for a two page CV.")

    failed = any(level == "FAIL" for level, _, _ in results)
    if args.json:
        print(json.dumps({"file": str(path), "results": [{"level": l, "check": n, "detail": d} for l, n, d in results],
                          "passed": not failed}, indent=2, ensure_ascii=False))
    else:
        print(f"Parse check: {path.name}")
        for level, name, detail in results:
            print(f"[{level}] {name}" + (f": {detail}" if detail else ""))
        counts = {lvl: sum(1 for l, _, _ in results if l == lvl) for lvl in ("PASS", "WARN", "FAIL")}
        print(f"\nRESULT: {'FAIL' if failed else 'PASS'}  ({counts['PASS']} pass, {counts['WARN']} warn, {counts['FAIL']} fail)")
        if args.dump:
            print("\n----- extracted text (what a parser sees) -----")
            print("\n".join(lines))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
