# Proper Search

A free skill from Jersey Proper (https://jerseyproper.com) for SEO, AEO and GEO. It works in Claude, Cursor and ChatGPT.

Ask things like:

- "Audit acme.com for SEO and AI search."
- "Write the schema and robots.txt fixes from that audit."
- "Write an answer-ready FAQ page for our roof repair service."
- "Build a prompt set to track whether ChatGPT and Perplexity recommend us."

## What's inside

- `SKILL.md` routes each request to Audit, Fix, Write or Track.
- `references/audit.md` has the Proper Score rubric (SEO 40%, AEO 30%, GEO 30%).
- `references/fix.md` has schema, meta, robots.txt, llms.txt templates and a developer handoff spec.
- `references/write.md` has the answer block pattern and page templates.
- `references/track.md` has the AI visibility prompt set, scoring and CSV log.
- `scripts/audit.py` runs a live SEO/GEO/AEO audit of a URL and prints a scored report (Markdown, JSON or HTML). Python 3, no installs.
- `scripts/page_signals.py` pulls raw on-page signals from a URL or saved HTML. Python 3, no installs.
- `assets/report-template.html` is the branded audit report template that `audit.py --format html` renders.
- `prompts/chatgpt-and-claude-web.md` is a copy-paste version for ChatGPT and Claude in the browser.

## Run the audit script

```bash
python3 scripts/audit.py https://example.com --format markdown
python3 scripts/audit.py https://example.com --format json --output audit.json
python3 scripts/audit.py https://example.com --format html --out report.html
python3 scripts/audit.py --file saved_page.html --url https://example.com --robots saved_robots.txt
```

## Install

See the [repository README](../../README.md) for Claude, Cursor and ChatGPT setup.

Free to use and share. Questions or want it done for you: https://jerseyproper.com
