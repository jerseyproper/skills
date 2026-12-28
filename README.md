# Jersey Proper Skills

Free, working AI skills from [Jersey Proper](https://jerseyproper.com), a creative studio in New Jersey that designs, builds and launches brands, websites and custom software.

Each skill is a folder with a `SKILL.md` file in the open Agent Skills format, plus the references and scripts it needs. The same folder works in Claude, Cursor and ChatGPT.

## Skills

| Skill | What it does |
|---|---|
| [propersearch](skills/propersearch/) | Audits a website for SEO, AEO and GEO with a Proper Score out of 100, writes the fixes (schema, titles, robots.txt, llms.txt, developer handoff), writes answer-ready pages and FAQs, and tracks whether ChatGPT, Perplexity and Claude mention a business. |

## Proper Search: what the audit checks

`skills/propersearch/scripts/audit.py` fetches a page live and checks:

| Area | Checks |
|---|---|
| Response | HTTP status, redirect chain, HTTPS and certificate validity, response time, HTML size |
| Technical SEO | Title (presence and length), meta description (presence and length), meta robots and X-Robots-Tag (noindex, nosnippet), canonical, viewport, `lang`, Open Graph, Twitter Card, H1 count, skipped heading levels, image alt text, internal links, robots.txt, XML sitemap, HTML size |
| Crawlability and AI access | robots.txt rules for Googlebot, Bingbot, Applebot, OAI-SearchBot, ChatGPT-User, Claude-SearchBot, Claude-User, PerplexityBot, Perplexity-User, GPTBot, ClaudeBot, Claude-Web, anthropic-ai, Google-Extended, Applebot-Extended, CCBot, Bytespider and meta-externalagent; sitemaps declared in robots.txt; `/llms.txt` and `/llms-full.txt` |
| Structured data | Every JSON-LD block parsed, detected `@type`s (including `@graph`), parse errors, Organization/LocalBusiness and sameAs, page-type schema |
| AEO content | Direct answer near the top, question headings, lists and tables, FAQ content and markup, freshness signals, sentence length and link density, content depth, section structure |
| GEO content | Entity schema and description, sameAs profiles, authorship and E-E-A-T signals, citable facts, outbound citations, contact and policy links, consistent brand name |

It scores Technical SEO, AEO and GEO from 0 to 100 and combines them with the Proper Score weights (40% / 30% / 30%), then lists findings as P0 (blocks indexing or citation), P1 (important) and P2 (polish). The agent then adds the qualitative review from the rubric: other pages, local presence, off-site mentions and an AI answer spot check.

## Install

Clone once:

```bash
git clone https://github.com/jerseyproper/skills.git jerseyproper-skills
```

### Cursor

From the cloned repository's parent folder:

```bash
mkdir -p .cursor/skills
cp -r jerseyproper-skills/skills/propersearch .cursor/skills/
```

Or install for your user account in `~/.cursor/skills/`. Then ask Cursor: "Audit example.com for SEO and AI search."

### Claude Code

```bash
mkdir -p .claude/skills
cp -r jerseyproper-skills/skills/propersearch .claude/skills/
# or for every project:
mkdir -p ~/.claude/skills && cp -r jerseyproper-skills/skills/propersearch ~/.claude/skills/
```

If you use the `skills` CLI: `npx skills add jerseyproper/skills`.

### Claude.ai

1. Download [propersearch.zip](https://jerseyproper.com/claude-skills/propersearch.zip), or zip the `skills/propersearch` folder so the ZIP contains `propersearch/SKILL.md`.
2. Go to Customize, then Skills. Click +, then Create skill, then Upload a skill, and choose the ZIP.
3. Type `/propersearch` or ask Claude to audit a site. Skills need code execution turned on to run the audit script.

For a Claude Project without skills, paste the contents of [prompts/chatgpt-and-claude-web.md](skills/propersearch/prompts/chatgpt-and-claude-web.md) into the project instructions.

### ChatGPT and Codex

Codex reads skills from `.agents/skills/`:

```bash
mkdir -p .agents/skills
cp -r jerseyproper-skills/skills/propersearch .agents/skills/
```

In ChatGPT on the web, either:

- Create a Custom GPT, paste [prompts/chatgpt-and-claude-web.md](skills/propersearch/prompts/chatgpt-and-claude-web.md) into its instructions, and upload the `propersearch` folder files as knowledge; or
- Paste that prompt into a chat, then send a URL. If Code Interpreter is available, upload the ZIP and ask ChatGPT to run `scripts/audit.py`.

## Requirements

The scripts need Python 3.8 or newer and use only the standard library. Nothing to install.

## License

MIT. See [LICENSE](LICENSE).

---

Built by [Jersey Proper](https://jerseyproper.com). Want a custom skill built on your team's process? [Start a project](https://jerseyproper.com/#contact).
