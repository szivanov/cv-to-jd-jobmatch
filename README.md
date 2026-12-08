# cv-job-match

A Claude skill that tailors a CV to a specific job posting. It is built to do three things at once: parse cleanly in applicant tracking systems, rank well when recruiters search, and stay fully truthful.

## What makes it different

- **An honest model of how screening works.** ATS software parses and ranks. It rarely auto-rejects. Knockout questions do. The skill optimizes for clean parsing, the posting's vocabulary and the human skim, not for an invented "ATS score".
- **Fit before effort.** Company, role shape and logistics are judged first, with a plain recommendation: tailor fully, tailor lightly, reach out directly, or skip.
- **No invented facts, checked by a script.** `check_facts.py` flags every number, tool and name in the tailored CV that has no trace in the source material.
- **Parsing verified, not assumed.** `check_parse.py` reads the finished file the way a parser does.
- **A fixed layout that parses.** `render_docx.py` builds a single-column .docx with real headings and bullets.
- **Job discovery.** Give it a CV and it builds a search profile, finds live postings on the boards where companies actually publish, opens each one to verify it, and ranks them into apply now, light pass, stretch and skip.
- **LinkedIn alignment.** A module that rewrites headline, About, skills and Open to work settings for recruiter search, with `check_linkedin.py` to keep the profile and the CV in agreement.
- **Covers the awkward cases.** Overqualified candidates, career changers, executives, contractors, gaps, repeat applications, exclusion clauses in postings, regional conventions.

## Install

Download `dist/cv-job-match.skill` and add it in Claude where you manage your skills. For Claude Code, clone this repository into `~/.claude/skills/cv-job-match/` (the folder name must be `cv-job-match`):

```
git clone https://github.com/szivanov/cv-to-jd-jobmatch ~/.claude/skills/cv-job-match
```

Scripts need Python 3 and `pip install python-docx`. PDF input also needs poppler (`pdftotext`) or `pip install pypdf`. Page counting for .docx files needs LibreOffice.

## Use

Give Claude a job posting and your CV and ask it to tailor the CV, check your fit, or run an ATS check. Examples:

- "Here is the posting and my CV. Should I apply, and if yes tailor it."
- "Quick check only: how well does my CV match this role?"
- "I have five postings. Which are worth a full tailored CV?"

## Scripts on their own

```
python scripts/render_docx.py examples/sample_cv.json -o Alex_Morgan_Resume_Sample.docx
python scripts/check_parse.py Alex_Morgan_Resume_Sample.docx --dump
python scripts/check_facts.py --source examples/sample_source.md \
    --output Alex_Morgan_Resume_Sample.docx --posting examples/sample_posting.txt
```

The files in `examples/` describe a fictional person.

## Limits

- No tool can guarantee an interview. Tailoring raises the chance of being found and read.
- Parsers differ between vendors. A parse check pass means nothing known to break parsing was found.
- The fact check catches new numbers and names. It cannot tell whether a sentence overstates real work, and it does not read numbers written as words.

## Tests

See `evals/RESULTS.md` for the blind comparison and the persona suite.

## License

See `LICENSE`.
