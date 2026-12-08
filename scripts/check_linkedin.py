#!/usr/bin/env python3
"""Check a LinkedIn profile draft against LinkedIn's field limits and against the CV.

Usage:
  python scripts/check_linkedin.py linkedin.json [--cv cv.docx] [--json]

The draft is a JSON file (see examples/sample_linkedin.json):
  {
    "target_titles": ["Senior Product Manager", "Product Lead"],
    "headline": "...",
    "about": "...",
    "positions": [{"title": "...", "company": "...", "dates": "March 2021 to Present", "description": "..."}],
    "skills": ["SQL", "A/B Testing"],
    "top_skills": ["SQL"],
    "open_to_work": {"titles": ["..."], "location_types": ["Remote"], "locations": ["Lisbon"]}
  }

Checks: character limits (headline 220, about 2,600, position title 100,
position description 2,000), target title early in the headline, each target
title present in a searchable field, top skills listed and backed by text, Open
to work filled in, and, with --cv, that every employer and date range on the
profile also appears on the CV plus a fact check with the CV as the source.

Limits are the ones LinkedIn applied in 2026. They change, so treat a limit
failure as "check in the app".
Exit code 1 when any FAIL is found.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _textio import read_text  # noqa: E402

LIMITS = {"headline": 220, "about": 2600, "position_title": 100, "position_description": 2000}
HEADLINE_WINDOW = 70
OPEN_TO_TITLES_MAX = 5
FILLER = ["seeking new opportunities", "looking for new opportunities", "open to opportunities",
          "results-driven", "passionate", "guru", "ninja", "rockstar", "visionary"]


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w+#/& ]", " ", str(text).lower())).strip()


def years(text: str) -> list[str]:
    return re.findall(r"(?:19|20)\d{2}", str(text))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("draft")
    ap.add_argument("--cv", help="the CV (or master CV) the profile must agree with")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    data = json.loads(Path(args.draft).expanduser().read_text(encoding="utf-8"))
    results: list[tuple[str, str, str]] = []

    def add(level: str, name: str, detail: str = "") -> None:
        results.append((level, name, detail))

    headline = str(data.get("headline") or "")
    about = str(data.get("about") or "")
    positions = data.get("positions") or []
    skills = [str(s) for s in (data.get("skills") or [])]
    top = [str(s) for s in (data.get("top_skills") or [])]
    targets = [str(t) for t in (data.get("target_titles") or [])]
    otw = data.get("open_to_work") or {}

    # limits
    for label, text, limit in (("Headline", headline, LIMITS["headline"]), ("About", about, LIMITS["about"])):
        if not text.strip():
            add("FAIL", f"{label} present", "empty")
        elif len(text) > limit:
            add("FAIL", f"{label} within {limit} characters", f"{len(text)} characters")
        else:
            add("PASS", f"{label} within {limit} characters", f"{len(text)} characters")
    for pos in positions:
        title, desc = str(pos.get("title") or ""), str(pos.get("description") or "")
        if len(title) > LIMITS["position_title"]:
            add("FAIL", "Position title within 100 characters", f"«{title[:40]}…» is {len(title)}")
        if len(desc) > LIMITS["position_description"]:
            add("FAIL", "Position description within 2,000 characters", f"{pos.get('company')}: {len(desc)}")

    # targeting
    if not targets:
        add("WARN", "Target titles given", "no target_titles in the draft, so targeting cannot be checked")
    else:
        if len(targets) > 3:
            add("WARN", "At most three role families", f"{len(targets)} target titles. A profile aimed at everything is found for nothing.")
        window = norm(headline[:HEADLINE_WINDOW])
        if any(norm(t) in window for t in targets):
            add("PASS", f"A target title in the first {HEADLINE_WINDOW} characters of the headline")
        else:
            add("WARN", f"A target title in the first {HEADLINE_WINDOW} characters of the headline",
                f"that part reads «{headline[:HEADLINE_WINDOW]}». It is all that shows in search results.")
        searchable = norm(" ".join([headline, about, " ".join(str(p.get("title") or "") for p in positions),
                                    " ".join(str(t) for t in (otw.get("titles") or []))]))
        missing = [t for t in targets if norm(t) not in searchable]
        if missing:
            add("WARN", "Every target title appears in a searchable field", "missing: " + ", ".join(missing))
        else:
            add("PASS", "Every target title appears in a searchable field")

    lowered = (headline + " " + about).lower()
    found_filler = [f for f in FILLER if f in lowered]
    if found_filler:
        add("WARN", "No filler phrases", ", ".join(found_filler))
    else:
        add("PASS", "No filler phrases")

    # skills
    if not skills:
        add("FAIL", "Skills listed", "no skills in the draft. Skills are a main recruiter filter.")
    else:
        add("PASS", "Skills listed", f"{len(skills)}")
        if len(skills) > 50:
            add("WARN", "Skills count", f"{len(skills)} skills. LinkedIn's limit has been 50 or 100 at different times: check in the app.")
        body = norm(" ".join([about] + [str(p.get("description") or "") + " " + str(p.get("title") or "") for p in positions]))
        orphan = [s for s in top if norm(s) not in {norm(x) for x in skills}]
        if orphan:
            add("FAIL", "Top skills are in the skills list", ", ".join(orphan))
        elif top:
            add("PASS", "Top skills are in the skills list")
        unbacked = [s for s in top if norm(s) not in body]
        if unbacked:
            add("WARN", "Top skills are backed by About or Experience text", "not mentioned: " + ", ".join(unbacked))
        elif top:
            add("PASS", "Top skills are backed by About or Experience text")

    # open to work
    if not otw:
        add("WARN", "Open to work preferences drafted", "none in the draft. Recruiters filter on it.")
    else:
        titles = otw.get("titles") or []
        if not titles:
            add("WARN", "Open to work: job titles", "none listed")
        elif len(titles) > OPEN_TO_TITLES_MAX:
            add("WARN", "Open to work: job titles", f"{len(titles)} listed. LinkedIn has allowed up to {OPEN_TO_TITLES_MAX}.")
        else:
            add("PASS", "Open to work: job titles", f"{len(titles)}")
        for key, label in (("location_types", "location types"), ("locations", "locations")):
            if otw.get(key):
                add("PASS", f"Open to work: {label}")
            else:
                add("WARN", f"Open to work: {label}", "empty")

    # consistency with the CV
    fact_report = ""
    if args.cv:
        cv_text = read_text(args.cv)
        cv_norm = norm(cv_text)
        for pos in positions:
            company, title, dates = str(pos.get("company") or ""), str(pos.get("title") or ""), str(pos.get("dates") or "")
            if company and norm(company) not in cv_norm:
                add("FAIL", "Employer also on the CV", f"«{company}» is not on the CV")
            base_title = re.split(r"[,(|]", title)[0].strip()
            if base_title and norm(base_title) not in cv_norm:
                add("FAIL", "Job title matches the CV", f"«{base_title}» at {company} is not on the CV")
            idx = cv_text.lower().find(company.lower()) if company else -1
            near = cv_text[max(0, idx - 250): idx + 350] if idx >= 0 else cv_text
            missing_years = [y for y in years(dates) if y not in near]
            if missing_years:
                add("FAIL", "Dates match the CV", f"{company}: {', '.join(missing_years)} not found next to this employer on the CV")
        if not any(level == "FAIL" and name in ("Employer also on the CV", "Job title matches the CV", "Dates match the CV")
                   for level, name, _ in results):
            add("PASS", "Employers, titles and dates agree with the CV")
        # Only claims are fact-checked. Target titles and Open to work preferences are wishes, not claims.
        claims = [headline, about] + skills
        for pos in positions:
            claims += [str(pos.get(k) or "") for k in ("title", "company", "dates", "description")]
        tmp = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
        tmp.write("\n".join(claims))
        tmp.close()
        cmd = [sys.executable, str(Path(__file__).with_name("check_facts.py")), "--source", args.cv, "--output", tmp.name]
        if targets:
            cmd += ["--allow", ",".join(targets)]
        done = subprocess.run(cmd, capture_output=True, text=True)
        fact_report = done.stdout
        if done.returncode == 0:
            add("PASS", "Fact check against the CV")
        else:
            add("FAIL", "Fact check against the CV", "the profile says things the CV does not. See the fact check below.")

    failed = any(level == "FAIL" for level, _, _ in results)
    if args.json:
        print(json.dumps({"results": [{"level": l, "check": n, "detail": d} for l, n, d in results],
                          "passed": not failed, "fact_check": fact_report}, indent=2, ensure_ascii=False))
    else:
        print(f"LinkedIn draft check: {args.draft}")
        for level, name, detail in results:
            print(f"[{level}] {name}" + (f": {detail}" if detail else ""))
        print(f"\nRESULT: {'FAIL' if failed else 'PASS'}")
        if fact_report and "RESULT: FAIL" in fact_report:
            print("\n----- fact check (CV as source, profile as output) -----")
            print(fact_report)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
