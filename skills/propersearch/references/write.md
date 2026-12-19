# Write mode

Goal: pages and sections that rank, get pulled into answer boxes, and give AI assistants clear sentences to quote. Written in the client's voice, using only facts the client can stand behind.

## Before writing

1. Confirm the page type and its one job: FAQ, service page, location page, comparison, pricing explainer, glossary entry, about page or blog post.
2. Pull the questions. Sources in order of trust: the owner, customer emails and reviews, People Also Ask results, competitor FAQs, community threads. List 5 to 15 and confirm the set if the owner is present.
3. Pull the facts. Prices or price ranges, timelines, service areas, process steps, credentials, years in business, guarantees. Anything you cannot confirm becomes `[CONFIRM: ...]`.
4. Learn the voice. Read two or three existing pages and match sentence length, formality and vocabulary. If the person gives a voice guide, follow it over everything here.

## The answer block

The core unit for AEO and GEO. Use it for every question on the page.

```
## [The question, in the customer's words]

[Direct answer in 40 to 60 words. First sentence answers the question outright.
Include one concrete fact: a number, a place, a timeframe, a name.]

[Supporting detail: steps, a short list, a table, exceptions, an example.]
```

Rules:
- The first sentence must make sense quoted alone, with the business name or subject in it. "Acme Plumbing serves all of Morris County, NJ" beats "We serve the whole county."
- One idea per paragraph. Lists for steps and options. Tables for comparisons and pricing tiers.
- State numbers precisely and keep units. "Most installs take 2 to 3 days" beats "installs are quick."
- No filler openers, no throat clearing, no restating the question.

## Page templates

### Service page

1. H1: the service and, if local, the place.
2. Two-sentence summary: what it is, who it is for, the key outcome.
3. Answer blocks: what is included, how much it costs, how long it takes, how it works (numbered steps), who it is a good fit for, what makes this provider different (facts only).
4. Proof: real reviews, case results or credentials the owner supplies.
5. FAQ: 4 to 8 answer blocks.
6. Clear next step with contact details.
7. Hand off schema (Service, FAQPage, BreadcrumbList) using `references/fix.md`.

### Location page

Only when the business truly serves that place. Each page needs content unique to the location: neighborhoods served, local details, local reviews, travel or response times, local regulations or seasonality. Never spin the same text with the town name swapped.

### FAQ page

Group by stage: before buying, pricing, process, after purchase. 10 to 25 answer blocks. Link each answer to the deeper page that covers it.

### Comparison or "best of" page

For queries like "X vs Y" or "best X for Y". Fair and specific. Include a comparison table, who each option suits, and where the client is not the best fit. Honest comparisons are the kind AI engines tend to cite.

### Glossary or explainer

One term per section, defined in the first sentence, followed by an example from the client's field.

### About page

Who founded it and when, where it operates, what it does in one sentence, credentials, notable work, how to verify (links to profiles, licenses, press). This page anchors the entity for GEO.

## Writing quality

- Plain, specific, human. Short sentences. Concrete nouns and verbs.
- Avoid em dashes, the "it's not X, it's Y" construction, triplet buildups, hype words (game-changing, seamless, cutting-edge, unlock, elevate, robust) and generic closers.
- Never invent statistics, reviews, quotes, credentials, client names or awards. Never claim "#1" or "best" unless the owner can show a source.
- Regulated fields: real estate copy must follow Fair Housing rules (describe the property and area, never who should live there). Health, legal and financial copy should avoid outcome promises and include any disclaimers the owner requires.

## Deliver

Give the copy in Markdown with headings intact, then the matching JSON-LD, then a short checklist of `[CONFIRM: ...]` items for the owner. Offer to adjust voice or length.
