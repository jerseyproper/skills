# Audit mode

Goal: a scored, evidence-based picture of how findable, answerable and citable the business is, with a short ranked list of what to do.

## Scope

Ask once whether they want a **Quick** audit (homepage plus up to 5 key pages, top issues only) or a **Full** audit (every meaningful page, all checks). If the request already says which, skip the question. If the person is clearly away or in a hurry, run Quick and say so at the top.

## Step 1. Collect

1. Homepage. Build a page map from the nav, footer and sitemap: About, Services (each one), Locations, Pricing, FAQ, Blog, Contact, Reviews or Case studies.
2. `robots.txt`, `sitemap.xml`, `llms.txt`. If a shell is available, `python3 scripts/audit.py <homepage> --format markdown` collects these plus crawler access, redirects, canonical, structured data and on-page signals in one run. See "Using the scored baseline from audit.py" in SKILL.md.
3. Key pages from the map. Quick: up to 5. Full: all service, location and about pages, plus the 5 most recent blog posts.
4. Off-site checks with web search:
   - `"Business Name"` and `"Business Name" + city` to see what shows up and who else ranks.
   - The business's Google Business Profile, if local. Note category, review count and rating as shown in search.
   - Two or three core customer questions, to see who currently wins the snippet or AI Overview.
   - Mentions on third-party sites: directories, press, industry lists, Reddit, review sites, Wikipedia or Wikidata.
5. AI spot check. Ask yourself the two most important buying questions (for example "best [service] in [city]") using web search, and note whether the business appears. Full AI tracking lives in Track mode; here it is a quick sample.

## Step 2. Score

Score each check as Pass (full points), Partial (half) or Fail (zero). Skip a check that does not apply, and rescale that category so it still totals its maximum. Show the math.

### SEO score (100)

| Area | Points | What to check |
|---|---|---|
| Crawl and index | 20 | robots.txt does not block key pages; sitemap exists, is referenced and lists real URLs; no stray `noindex`; canonicals point to the right URL; https and one preferred host |
| Titles and meta | 15 | unique title per page, 30 to 60 characters, leads with the topic; meta description 120 to 160 characters and specific; no duplicates |
| Headings and structure | 10 | exactly one H1 per page that names the topic; logical H2 and H3 outline |
| Content depth | 15 | each service has its own page; pages say who, what, where, price or process; no thin or duplicated pages |
| Internal linking | 10 | key pages reachable within 3 clicks; descriptive anchor text; no broken links found |
| Media and accessibility | 5 | images have alt text; file sizes reasonable |
| Performance and mobile | 10 | viewport tag present; no obvious render blockers; note Core Web Vitals if PageSpeed data is available, otherwise mark unverified |
| Local presence | 15 | consistent name, address and phone (NAP) on site and in profiles; Google Business Profile exists with correct category; reviews present and recent. Rescale away if the business is online only |

### AEO score (100)

| Area | Points | What to check |
|---|---|---|
| Question coverage | 25 | the site answers the real customer questions found in Step 1, in words customers use |
| Answer format | 25 | each question gets a heading phrased as the question and a direct 40 to 60 word answer right under it, then detail |
| Structured data | 20 | valid JSON-LD for Organization or LocalBusiness, plus Service, FAQPage, Product, Article or BreadcrumbList where they fit |
| Snippet readiness | 15 | lists, steps and tables for process, pricing and comparisons; definitions stated plainly |
| Freshness | 15 | visible updated dates on content that changes; prices, hours and policies current |

### GEO score (100)

| Area | Points | What to check |
|---|---|---|
| AI crawler access | 15 | robots.txt allows search crawlers OAI-SearchBot, Claude-SearchBot, PerplexityBot and Bingbot; note how training crawlers GPTBot, ClaudeBot and Google-Extended are handled and whether that matches the owner's intent |
| Entity clarity | 20 | one consistent business name, a one-sentence description of what it is, `sameAs` links to official profiles, an About page with founders and history |
| Citable facts | 20 | specific numbers, prices, service areas, years, credentials and outcomes stated in plain sentences an AI could quote |
| Third-party corroboration | 25 | the business appears on independent sites: directories, reviews, press, lists, communities. AI answers lean heavily on these |
| Authorship and trust | 10 | named people with real credentials; contact details; policies; reviews shown on site |
| AI spot check | 10 | appears in the sample AI answers from Step 1 (full points), appears without a link (partial), absent (zero) |

### Proper Score

`Proper Score = round(SEO x 0.40 + AEO x 0.30 + GEO x 0.30)`

Grade bands: 85 and up **Proper**. 70 to 84 **Solid**. 50 to 69 **Patchy**. Under 50 **Invisible**.

## Step 3. Report

Structure:

1. **Business profile** (from SKILL.md).
2. **Scorecard.** Proper Score and grade, then SEO, AEO and GEO with a one-line reason each.
3. **Top 5 moves.** The five changes with the best impact for the effort, each with page, evidence, fix and effort (Quick win, Half day, Project).
4. **Findings by discipline.** SEO, AEO, GEO. For each check: status, evidence, why it matters, fix.
5. **Competitor snapshot.** For each competitor, one line on where they beat the client and where they are weak. Only include what you actually observed.
6. **What we could not verify.** Every skipped or unconfirmed check.
7. **Next step offer.** Usually Fix mode on the top 5.

For a Full audit, or on request, generate the HTML report with `python3 scripts/audit.py <homepage> --format html --out report.html` instead of hand-coding HTML. The script renders `assets/report-template.html` with the score ring, pillar scores, filterable findings, AI crawler matrix and signals checklist. Findings stay in the same priority order as the Markdown version. If no shell is available, copy `assets/report-template.html` and fill its `{{TOKENS}}` by hand.

## Scoring discipline

- Do not round up out of kindness. A business that is absent from AI answers and has no third-party mentions scores low on GEO even if the site looks great.
- Do not penalize what does not apply. An online-only software company does not lose points for lacking a street address.
- Same site, same evidence, same score. If you re-audit, re-check every item rather than adjusting the old numbers.
