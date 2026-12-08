#!/usr/bin/env python3
"""Fabrication check for a tailored CV.

Compares a tailored CV against the person's source material (base CV, older CVs,
notes of facts they confirmed) and flags anything in the tailored version that
has no trace in the sources:

  FAIL  numbers that appear nowhere in the sources
  FAIL  proper terms (tools, products, employers, acronyms) absent from the sources
  WARN  numbers whose unit changed (70 in the source, 70% in the output)
  WARN  ownership verbs (led, owned, architected ...) the sources never use
  WARN  words that came from the job posting and have no source evidence

Usage:
  python scripts/check_facts.py --source base_cv.docx [--source notes.md ...] \
      --output tailored_cv.docx [--posting posting.txt] [--allow "Term,Other Term"] [--json]

Exit code 1 when any FAIL is found. Supported files: .txt .md .json .docx .pdf

Sources and output must be in the same language. For a CV that will be sent in
another language, check the draft in the source language first, then translate.

This is a net, not a judge. It catches invented numbers and imported keywords.
It cannot tell whether "improved onboarding" overstates what happened, and it
does not read numbers written as words. A clean run does not replace asking the
person to confirm the lines that were reworded.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _textio import read_text  # noqa: E402

TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9+#]*(?:[./&'’][A-Za-z0-9+#]+)*")
NUMBER = re.compile(r"(?<![\w.])([$€£]?)(\d[\d,]*(?:\.\d+)?)\s?(%|percent\b|[kKmMbB]\b|\+)?")
URLISH = re.compile(r"\S+@\S+|https?://\S+|www\.\S+|\b\S+\.(?:com|org|net|io|me|rs|co|dev|ai)(?:/\S*)?", re.I)
PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
SENT_END = re.compile(r"[.!?:;•·|]$")

STOP = set(
    "a an and are as at be been but by for from had has have in into is it its of on or that the "
    "their then there these this to was were which while will with within without over under per "
    "via than also not all any each more most other some such only own same so too very can".split()
)
HEADING_WORDS = set(
    "professional summary profile experience work employment history skills core technical education "
    "certifications certification languages language projects awards publications references contact "
    "present current january february march april may june july august september october november "
    "december jan feb mar apr jun jul aug sep sept oct nov dec".split()
)
STRONG_VERBS = (
    "led owned managed directed headed architected founded launched pioneered spearheaded drove "
    "established created designed built negotiated secured won doubled tripled"
).split()


def clean(text: str) -> str:
    text = URLISH.sub(" ", text)
    text = PHONE.sub(" ", text)
    text = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", text)          # markdown headings
    text = re.sub(r"\*+|`+|(?<!\w)_+|_+(?!\w)", " ", text)      # markdown emphasis
    return text.replace(" ", " ")


def stem(word: str) -> str:
    w = word.lower().replace("’", "'")
    if w.endswith("'s"):
        w = w[:-2]
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    for suffix, min_len in (("ing", 6), ("ed", 5), ("es", 5), ("s", 4)):
        if w.endswith(suffix) and len(w) >= min_len and not w.endswith("ss"):
            return w[: -len(suffix)]
    return w


def stems_of(text: str) -> set[str]:
    out: set[str] = set()
    for tok in TOKEN.findall(text):
        out.add(stem(tok))
        for part in re.split(r"[./&'’]", tok):
            if part:
                out.add(stem(part))
    return out


def numbers_of(text: str) -> dict[str, set[str]]:
    """Map of bare number -> set of unit markers seen with it ('' % k m b +)."""
    found: dict[str, set[str]] = {}
    for currency, digits, unit in NUMBER.findall(text):
        core = digits.replace(",", "").rstrip(".")
        if "." in core:
            core = core.rstrip("0").rstrip(".")
        unit = (unit or "").lower()
        unit = "%" if unit in ("%", "percent") else unit
        marker = unit if unit in ("%", "k", "m", "b") else ""
        found.setdefault(core, set()).add(marker)
    return found


def context(line: str, needle: str, width: int = 90) -> str:
    idx = line.find(needle)
    start = max(0, idx - width // 2)
    snippet = line[start : start + width].strip()
    return ("…" if start > 0 else "") + snippet + ("…" if start + width < len(line) else "")


def proper_terms(text: str) -> dict[str, str]:
    """Tokens that look like names: capitalised mid-sentence, acronyms, CamelCase, or with digits."""
    seen: dict[str, str] = {}
    for line in text.splitlines():
        prev_end = True
        short_item = len(TOKEN.findall(line)) <= 3 and ":" not in line   # a lone skill or title on its own line
        for match in TOKEN.finditer(line):
            tok = match.group(0)
            before = line[: match.start()].rstrip()
            initial = prev_end or not before or bool(SENT_END.search(before))
            prev_end = False
            has_upper = any(c.isupper() for c in tok)
            acronym = tok.isupper() and len(tok) >= 2
            camel = any(c.isupper() for c in tok[1:]) and not tok.isupper()
            digit = any(c.isdigit() for c in tok)
            if not (acronym or camel or digit or (has_upper and (not initial or short_item))):
                continue
            if tok.lower() in STOP or tok.lower() in HEADING_WORDS:
                continue
            if len(tok) == 1 and tok.isalpha():
                continue
            seen.setdefault(tok, context(line, tok))
    return seen


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", action="append", required=True, help="base CV or confirmed-facts file (repeatable)")
    ap.add_argument("--output", required=True, help="the tailored CV to check")
    ap.add_argument("--posting", help="job posting text, to spot imported keywords")
    ap.add_argument("--allow", default="", help="comma separated terms to accept (confirmed in conversation)")
    ap.add_argument("--target-title", default="", help="the posting's job title, when the summary names it as the target")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    args = ap.parse_args()

    source_text = clean("\n".join(read_text(p) for p in args.source))
    allowed = [a.strip() for a in args.allow.split(",") if a.strip()]
    if args.target_title.strip():
        allowed.append(args.target_title.strip())
    source_text += "\n" + "\n".join(allowed)
    output_text = clean(read_text(args.output))
    posting_text = clean(read_text(args.posting)) if args.posting else ""

    src_stems = stems_of(source_text)
    src_numbers = numbers_of(source_text)
    out_numbers = numbers_of(output_text)

    new_numbers, unit_changes = [], []
    for core, markers in sorted(out_numbers.items(), key=lambda kv: kv[0]):
        line = next((ln for ln in output_text.splitlines() if re.search(rf"(?<![\d.]){re.escape(core)}(?!\d)", ln.replace(",", ""))), "")
        if core not in src_numbers:
            new_numbers.append({"value": core + "".join(sorted(markers)), "where": context(line, core[:3])})
        else:
            extra = {m for m in markers if m} - src_numbers[core]
            if extra:
                unit_changes.append({"value": core + "".join(sorted(extra)), "source_has": core + "/".join(sorted(src_numbers[core])), "where": context(line, core[:3])})

    post_stems = stems_of(posting_text) if posting_text else set()
    new_terms, new_wording = [], []
    for term, where in proper_terms(output_text).items():
        parts = [p for p in re.split(r"[./&'’]", term) if p]
        if stem(term) in src_stems or all(stem(p) in src_stems or p.lower() in STOP for p in parts):
            continue
        name_like = (term.isupper() and len(term) >= 2) or any(c.isdigit() for c in term) or any(c.isupper() for c in term[1:])
        # With a posting to compare against, a plain capitalised word is a hard flag only when it
        # also appears in the posting (an imported keyword). Otherwise it is usually a label or an
        # acronym spelled out, and is listed for a look instead.
        if posting_text and not name_like and stem(term) not in post_stems:
            new_wording.append({"term": term, "where": where})
        else:
            new_terms.append({"term": term, "where": where})

    out_stems = stems_of(output_text)
    strong = [v for v in STRONG_VERBS if stem(v) in out_stems and stem(v) not in src_stems]

    imported = []
    if posting_text:
        flagged = {stem(t["term"]) for t in new_terms}
        for tok in sorted({t.lower() for t in TOKEN.findall(output_text)}):
            s = stem(tok)
            if len(tok) < 4 or tok in STOP or tok in HEADING_WORDS or s in src_stems or s in flagged:
                continue
            if s in post_stems:
                imported.append(tok)
        imported = sorted(set(imported))

    report = {
        "fail": {"new_numbers": new_numbers, "new_terms": new_terms},
        "warn": {"new_capitalised_wording": new_wording, "unit_changes": unit_changes, "strong_verbs_not_in_source": strong, "words_from_posting_without_source": imported},
    }
    failed = bool(new_numbers or new_terms)

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1 if failed else 0

    print(f"Fact check: {args.output}")
    print(f"Sources: {', '.join(args.source)}" + (f" (+{len(allowed)} allowed terms)" if allowed else ""))
    print()

    def section(level: str, title: str, rows: list, fmt) -> None:
        mark = "PASS" if not rows else level
        print(f"[{mark}] {title}: {len(rows)}")
        for row in rows:
            print("   - " + fmt(row))

    section("FAIL", "Numbers with no trace in the sources", new_numbers, lambda r: f"{r['value']}   «{r['where']}»")
    section("FAIL", "Names, tools and terms absent from the sources", new_terms, lambda r: f"{r['term']}   «{r['where']}»")
    section("WARN", "Capitalised words new to the page (labels, spelled-out acronyms or names: look)", new_wording, lambda r: f"{r['term']}   «{r['where']}»")
    section("WARN", "Numbers whose unit changed", unit_changes, lambda r: f"{r['value']} (sources have {r['source_has']})   «{r['where']}»")
    section("WARN", "Ownership verbs the sources never use", strong, lambda r: r)
    if args.posting:
        section("WARN", "Words taken from the posting with no source evidence", imported, lambda r: r)
    print()
    if failed:
        print("RESULT: FAIL. Confirm each flagged item with the person, then either add it to a")
        print("confirmed-facts file passed as --source, list it under --allow, or remove it from the CV.")
    else:
        print("RESULT: PASS. Nothing new was found. Still ask the person to confirm reworded lines.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
