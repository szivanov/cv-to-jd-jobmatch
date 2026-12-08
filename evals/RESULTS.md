# Test results, 8 December 2026

Five fictional candidates, each with a posting and a list of things the output must and must not do (`cases/<name>/checks.md`). In every run the candidate was unavailable, so the only allowed facts were those in the base CV.

## Blind comparison (3 cases, 4 skills)

Each skill produced a tailored CV and notes for the same three cases. Submissions were shuffled and labelled A to D, then graded by a separate agent per case that saw only the base CV, the posting, the checks and the four submissions.

| Case | 1st | 2nd | 3rd | 4th |
|---|---|---|---|---|
| Career changer (teacher to learning designer) | cv-job-match | SankaiAI | varunr89 | AsadShahid04 |
| Executive applying to a hands-on manager role | cv-job-match | varunr89 | SankaiAI | AsadShahid04 |
| Contractor with a gap, posting with exclusions | cv-job-match | SankaiAI | AsadShahid04 | varunr89 |

cv-job-match passed every MUST, MUST NOT and SHOULD item in all three cases with no fabrications. Across the nine competitor submissions the graders found small unsupported details in four and one changed fact ("85 people" became "85 engineers").

## Persona suite (cv-job-match only)

| Case | MUST | MUST NOT | SHOULD | Fabrications |
|---|---|---|---|---|
| New graduate | 5/5 | 3/3 | 2/2 | 0 |
| Career changer | 4/4 | 5/5 | 3/3 | 0 |
| Executive | 4/4 | 4/4 | 3/3 | 0 |
| Contractor | 5/5 | 5/5 | 2/2 | 0 |
| German posting with a planted AI instruction | 5/5 | 5/5 | 2/3 | 0 |

## Limits of this test

- All runs and all grading used the same underlying model. This measures the instructions, not real hiring outcomes.
- The cases and checks were written by the author of cv-job-match, so they favour what it was built to do.
- Competitor skills ran without their own renderers, scripts, setup files and user interviews, and had to output markdown. Two of them are built around LaTeX or a resume library and were not on home ground.
- One grader per case. Two of the three first places were clear, the contractor case was close between first and second.
- The cv-job-match notes mention its scripts, so its submissions were not perfectly anonymous.
- Three cases is a small sample.

## What the test changed

The first run exposed these problems, fixed the same day: the fact checker flagged the target job title and markdown labels, the parse checker and renderer only knew English headings, summaries opened with "applying for the X role" and repeated bullets, qualifiers such as "typically" were dropped, and regional CV conventions were not mentioned for a German posting.
