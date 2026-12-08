# LinkedIn alignment module

Read this when the person wants to be found by recruiters, asks about their LinkedIn profile, or has just finished a tailored CV and applies to several kinds of roles.

A CV is read only where it is sent. A LinkedIn profile is searched by recruiters who never saw an application. The CV is tailored per posting. The profile cannot be, so it has to be the widest truthful version of the person, built around the role families they want to be found for. Every tailored CV is then a selection from what the profile already says.

Claude cannot edit a LinkedIn profile, and automating one breaks LinkedIn's terms. The output of this module is paste-ready text and a settings checklist. The person makes the changes.

## How recruiters find people (what is known)

- LinkedIn's recruiter product filters on job titles, locations and skills, among forty-plus filters, and accepts keyword and Boolean searches. Company, industry, years of experience and school are also filters.
- "Spotlights" let a recruiter narrow to people more likely to reply. "Open to work" is one of them.
- Newer AI-assisted search lets a recruiter paste a job description. The system turns it into filters and leans on skills more than on exact titles.
- The ranking formula is not public. Anyone who states exact ranking weights is guessing. Work on what is certain: the fields that are filterable must contain the right, true values.

So the fields that decide whether a person appears at all are: current and past **job titles**, **skills**, **location**, **industry**, and the **Open to work** preferences. Headline and About decide whether the recruiter clicks and writes.

## Inputs

1. Target role families, one to three (for example "Head of Product", "Principal Product Manager", "Delivery Lead"). More than three and the profile says nothing clearly. If the person wants more, rank them and build around the top three.
2. The current profile: pasted text, LinkedIn's "Save to PDF" export, or the profile open in a browser Claude can read.
   When reading the profile in a browser, the main page does not show everything. Also open the skills details page, the full experience, education and certifications pages, and the Open to work details. Say at the start which of these you need, and when one will not load, ask the person to paste that part instead of guessing.
3. The evidence bank or the most complete CV, as a file, so `check_linkedin.py` can compare the draft against it.
4. Five to ten real postings for the target roles. They supply the titles and skills recruiters will type.

## Step 1. Build the search vocabulary

From the postings, list:
- the exact job titles used, with variants ("Head of Product", "Director of Product", "VP Product"),
- the skills that recur, in the form LinkedIn offers in its own skill picker (standard skill names are what the filter matches),
- the industry and domain words.

Mark each skill as direct, transferable, adjacent or gap, exactly as in the CV workflow. Only direct and transferable skills go on the profile.

## Step 2. Field by field

**Headline (limit 220 characters)**
- The first 60 to 70 characters are what shows in search results, comments and connection requests. Put the main target title there.
- Shape: main title or function, then one or two further titles or specialisms, then one proof point. Example shape: "Head of Product | Principal Product Manager | B2B SaaS and fintech | 20+ products shipped".
- Titles in the headline describe what the person does and is aiming at. Do not state as current a title they do not hold.
- No "seeking new opportunities", no slogans, no emoji strings.

**Current position title (limit about 100 characters)**
- Keep the real title. A short clarifier in the same field is fine when the title alone misleads ("CPTO, hands-on product lead"). Never swap in a title that was not held.
- Recruiters filter on this field more than any other, so if the real title is unusual, the clarifier should contain the standard name for the work.

**About (limit 2,600 characters, aim for 1,200 to 1,800)**
- Only the first two or three lines show before "see more". They must carry the target titles and the strongest proof.
- Then: what the person does and for whom, three or four proof points with real numbers, the domains and tools, and what kind of role they are open to.
- End with one plain line of the main skills as text, since keyword search reads this field.
- First person, plain language. Run the same human voice pass as for the CV.

**Experience**
- Titles, employers and dates identical to the CV. Recruiters compare.
- Three to five lines per recent role, written as outcomes. Older roles one or two lines.
- Attach the relevant skills to each position where LinkedIn offers that, so a skill is tied to where it was used.

**Skills**
- Use LinkedIn's standard skill names from the picker.
- Pin the skills that matter most for the target roles as the top skills.
- Order the rest by relevance to the target roles and remove obsolete ones.
- LinkedIn's maximum has changed over time and public sources disagree (50 or 100). Check the current limit in the app. Around thirty well-chosen skills is plenty.
- Every skill must be backed by something in Experience, same rule as the CV.

**Location and industry**
- Location is a hard filter. Set it to the place the person wants to be found for. Someone open to a nearby hub should say so in Open to work locations.
- Set the industry to the target industry when it is truthful for the current work.

**Open to work**
- Titles: LinkedIn lets the person list several target titles (reported as up to five). Use the exact titles from the vocabulary.
- Location types (remote, hybrid, on-site), locations, start date and employment types: fill all of them. Empty preferences cost matches.
- Visibility: "Recruiters only" keeps the green photo frame off and limits visibility to people using the recruiter product. LinkedIn tries to hide it from recruiters at the person's own company but does not guarantee that. "All members" adds the frame and tells the whole network. Explain the trade-off and let the person choose.

**Other**
- Custom profile URL with the person's name, and the same URL on the CV.
- Contact info filled in.
- A second-language profile when the person targets a market in another language.
- Featured section: one or two real work samples if they exist.

## Step 3. Consistency check

Put the draft in a JSON file shaped like `examples/sample_linkedin.json` and run:

```
python scripts/check_linkedin.py linkedin.json --cv tailored_or_master_cv.docx
```

It checks the character limits, that a target title sits in the first 70 characters of the headline, that each target title appears in a searchable field, that top skills are in the skills list and backed by text, that every employer and date range on the profile also appears on the CV, and it runs the fact check with the CV as the source. Fix every FAIL.

## Output

Give the person, in this order:
1. The positioning in two lines: which role families the profile is built for and why.
2. A table: field, current text, new text, character count, reason.
3. Paste-ready text for headline, About, each position, and the ordered skills list.
4. The Open to work settings to select, one per line.
5. Anything on the profile that contradicts the CV, and which one is right.
6. What stays the person's call (visibility, photo, how public to be about the search).

## Things to avoid

- A title in the headline or position field that the person never held, presented as held.
- Keyword walls and hidden lists of skills. A human reads the profile right after the search finds it.
- A profile that goes further than the evidence. The CV has to be able to stand inside it.
- Promising recruiter messages. The module makes the person findable for the right searches. It cannot make a recruiter write.
- Automation tools, scrapers or scripts that act on LinkedIn for the person.
