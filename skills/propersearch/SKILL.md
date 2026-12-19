---
name: propersearch
description: Jersey Proper's free search visibility suite for any business. Audits a website for SEO, AEO and GEO with a Proper Score, writes the fixes (schema, meta, robots.txt, llms.txt, FAQ blocks, dev handoff specs), produces answer-ready content, and tracks whether ChatGPT, Perplexity, Claude, Gemini and Google AI Overviews mention the business. Use when someone asks to audit a site for search or AI visibility, improve rankings, get cited or recommended by AI assistants, fix schema or technical SEO, write FAQ or service pages built to be quoted, or check and track how AI engines describe a brand.
---

# Proper Search

A free skill from Jersey Proper (jerseyproper.com), a boutique creative studio in Montville, NJ. It covers three disciplines as one system.

- **SEO** (search engine optimization). Getting found and ranked in classic search results: crawlability, indexation, on-page signals, speed, local presence, links.
- **AEO** (answer engine optimization). Getting picked as the direct answer: featured snippets, People Also Ask, voice answers, AI Overviews. Pages need clean question-and-answer structure.
- **GEO** (generative engine optimization). Getting mentioned, cited and recommended by AI assistants such as ChatGPT, Perplexity, Claude, Gemini and Copilot. This depends on entity clarity, citable facts, third-party corroboration and letting the right AI crawlers in.

The three overlap. A page that is crawlable, clearly structured and full of specific, verifiable facts tends to win in all three.

## Pick the mode

Read the request and choose one or more modes. Then read only the reference file for that mode.

| Mode | When | Reference |
|---|---|---|
| Audit | "audit", "score", "how does my site do", "why am I not showing up", a bare URL with a search question | `references/audit.md` |
| Fix | "fix", "write the schema", "what should I change", "give my developer a spec", after an audit | `references/fix.md` |
| Write | "write an FAQ", "service page", "location page", "make this page answer-ready", "rewrite for AI" | `references/write.md` |
| Track | "does ChatGPT know us", "are we cited", "AI visibility", "monitor", "check again", a pasted visibility log | `references/track.md` |

If the person only gives a URL and says "help with SEO" or similar, run Audit, then offer Fix as the next step. When several modes apply, run them in the order Audit, Fix, Write, Track, and carry findings forward so later modes build on earlier ones.

## Gather the basics once

Before any mode, collect what you can from the request and the site itself. Ask only for what you cannot find, in one short message.

1. The website URL.
2. What the business sells and who it sells to.
3. Where it operates: one location, a service area, national or online only.
4. Two to five competitors, if they know them. If not, find likely ones from search results.
5. The questions customers ask before buying. If unknown, draft them from the site, People Also Ask results and reviews, then confirm.

Keep these in a short "Business profile" block at the top of every deliverable so each mode reuses it.

## How to read a site

Use whatever this environment offers, in this order.

1. **A shell with network access** (Claude Code, Cursor, Codex, ChatGPT with code execution, a local terminal). For an audit, run `python3 scripts/audit.py <url> --format markdown` on the homepage and `python3 scripts/audit.py <key page> --format json` on other key pages. `audit.py` fetches the page, `/robots.txt`, sitemaps, `/llms.txt` and `/llms-full.txt`, checks access for search and AI crawlers, parses JSON-LD, and prints a scored baseline (Technical SEO, AEO, GEO) with P0/P1/P2 findings. Add `--format html --out report.html` to write the branded HTML report directly. Use `python3 scripts/page_signals.py <url>` when you only need the raw on-page signals for one page. Both scripts are Python 3 standard library only, and both accept `--file saved.html --url <url>` for saved HTML.
2. **A web fetch tool.** Ask it for the raw HTML including head tags and JSON-LD, plus the visible text. Fetch robots.txt and sitemap.xml directly.
3. **A browser tool.** Open the page and read the DOM.
4. **No shell and no browsing (a pasted prompt in ChatGPT or Claude chat).** Follow `prompts/chatgpt-and-claude-web.md`: ask the person to paste the page source, robots.txt and sitemap, or to say which items they cannot provide, and mark those checks as not verified.
5. **Nothing works.** Ask the person to paste the page source or upload saved HTML, then run `scripts/audit.py --file page.html --url <url>` if a shell exists, or read it directly.

Never report something as missing unless you actually checked for it. If a fetch failed, say the check was skipped and why. A fetch tool that summarizes pages may drop head tags and JSON-LD, so treat "no schema found" from a summary as unconfirmed and ask for the source when it matters.

## Using the scored baseline from audit.py

In Audit mode, treat the `audit.py` output as measured evidence, not as the final Proper Score.

- Map its three scores to the rubric in `references/audit.md`: Technical SEO feeds the SEO score, AEO feeds AEO, GEO feeds GEO. The script scores one page plus site-wide files. The rubric also covers other pages, local presence, off-site corroboration and an AI spot check, so adjust with what you observe elsewhere and say what you changed.
- Quote the script's evidence (the actual title, canonical, robots rule, schema types) in findings.
- Checks marked SKIPPED were not measured. Report them under "What we could not verify" rather than as passes or failures.
- A blocked training crawler (GPTBot, ClaudeBot, Google-Extended and similar) is reported as INFO because it is the owner's choice. A blocked AI search crawler (OAI-SearchBot, Claude-SearchBot, PerplexityBot) is a real GEO finding.
- The script flags a missing llms.txt as a low-weight P2. Keep it optional, as the standards below say.

## Standards that apply to every mode

- **Evidence over opinion.** Every finding names the page, what was observed and why it matters. Quote the actual title tag, the actual H1, the actual robots rule.
- **Be honest about uncertainty.** Search and AI systems change often and do not publish their ranking rules. Say "likely" or "commonly observed" when that is the truth. Do not promise rankings, citations or traffic.
- **Know what is current.** Google limits FAQ rich results to authoritative government and health sites and no longer shows HowTo rich results, so FAQPage and HowTo schema are still worth adding for machine understanding but should not be sold as a way to win rich results. llms.txt is a proposed convention with no confirmed adoption by the major engines; recommend it as low-cost and optional. When a detail could have changed, check it with a web search before stating it.
- **Prioritize.** Rank every recommendation by impact and effort. Lead with the few changes that matter most.
- **Respect the business.** Match the client's voice in anything you write for their site. Never invent reviews, testimonials, credentials, awards, statistics or client names. Mark anything that needs the owner's input as `[CONFIRM: ...]`.
- **Plain writing.** Short sentences, concrete nouns, no hype. Avoid em dashes and the "it's not X, it's Y" construction in every deliverable.

## Deliverables

Default to a single Markdown report in the conversation for short jobs. For a full audit, or when the person wants something to share with a client or boss, generate the branded HTML report with `python3 scripts/audit.py <url> --format html --out report.html` and deliver that file or open it as an artifact. Do not hand-code the HTML. The script fills `assets/report-template.html`, the single source of truth for the design. Only when no shell is available, copy that template and fill its `{{TOKENS}}`, keeping the same layout. Then add anything the script cannot measure (business profile, competitor snapshot, off-site checks) as a short Markdown note beside the report, or as extra findings that follow the template's `.finding` markup. Keep the "Generated with Proper Search by Jersey Proper" footer unless the person asks to remove it.

End every deliverable with the single most useful next step, phrased as an offer. Examples: "Want me to write the schema for these three pages?" or "Want a 20-prompt tracking set so we can measure this next month?"
