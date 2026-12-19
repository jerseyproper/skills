# Track mode

Goal: a repeatable measure of whether AI assistants and answer engines mention, cite and recommend the business, compared over time.

AI answers vary by engine, by wording, by location and from one run to the next. One check proves little. Track a fixed prompt set on a schedule and look at the trend.

## Step 1. Build the prompt set

Write 15 to 30 prompts the business's customers would actually type. Mix four kinds, roughly evenly:

| Kind | Example |
|---|---|
| Category | "best [service] in [city]", "top [product type] for [audience]" |
| Problem | "how do I fix [problem]", "who can help with [situation] near [place]" |
| Comparison | "[client] vs [competitor]", "alternatives to [competitor]" |
| Brand | "what is [client]", "is [client] legit", "[client] reviews", "[client] pricing" |

Give each prompt an ID (P01, P02, ...). Keep the wording fixed between runs. Save the set at the top of the log so the next run uses the same prompts.

## Step 2. Run it

Engines to cover, as available: ChatGPT (with search on), Perplexity, Claude (with web search), Gemini, Microsoft Copilot, and Google AI Overviews (a normal Google search).

Who runs what:
- **Claude can run** prompts through its own web search and, if a browser tool is available, through engines that work without a sign-in. Note the engine and method for every row.
- **The person runs the rest.** Give them the prompt list as a copyable block and ask them to paste each engine's answer back, or a screenshot. Use a logged-out or private window and note the city they searched from.

Do not fill in results for an engine you did not actually check.

## Step 3. Score each answer

For each prompt and engine, record:

| Field | Values |
|---|---|
| Mentioned | Yes / No |
| Position | 1st, 2nd, 3rd... among businesses named, or blank |
| Cited | Linked to the client's site (Yes / No), plus other cited URLs |
| Sentiment | Positive, Neutral, Negative |
| Accuracy | Correct, Outdated, Wrong (quote the wrong claim) |
| Competitors named | List |

Visibility score per run:

- Mention rate = prompts where the client is mentioned / prompts checked
- Citation rate = prompts where the client's site is cited / prompts checked
- Share of voice = client mentions / all business mentions across answers
- Accuracy issues = count of Wrong or Outdated claims

Report each per engine and overall.

## Step 4. The log

Keep one CSV the person saves and brings back each run. Columns:

```
run_date,engine,method,location,prompt_id,prompt,mentioned,position,cited,cited_urls,sentiment,accuracy,accuracy_note,competitors
```

When the person returns with an earlier log, load it, run the same prompt IDs, append new rows, and report the change since last run: mention rate, citation rate, share of voice, new or fixed accuracy problems, and which competitors gained or lost.

## Step 5. Turn results into actions

Map each pattern to a fix:

| Pattern | Likely cause | Action |
|---|---|---|
| Absent on category prompts | Weak third-party corroboration | Get listed on the pages the engines cite for those prompts (see cited URLs) |
| Mentioned but never linked | Site lacks a quotable page for that question | Write an answer-block page in Write mode |
| Wrong facts | Outdated profiles or conflicting info online | Fix the source the engine cited, then the site, then profiles |
| Competitor always first | They own the cited sources | Study their cited URLs and close the gap honestly |
| Absent everywhere, including brand prompts | Entity not established or crawlers blocked | Check robots.txt and entity clarity in Audit mode |

The cited URLs column is the most useful data in the log. It shows exactly which pages the engines trust for this category.

## Cadence

Monthly is enough for most businesses. Re-run two to four weeks after a batch of fixes ships. If the person wants a recurring reminder and the environment supports scheduled tasks, offer to set one up.
