# Fix mode

Goal: turn findings into ready-to-paste code and copy, plus a clear spec a developer or an AI coding agent can execute.

Start from audit findings if they exist in the conversation. If not, run a Quick audit first or ask which specific problem to fix.

## Output format

For every fix, give four things:

1. **Where.** The exact page URL and, if known, the file or CMS field (for example "Squarespace > Page settings > SEO title", "WordPress > Yoast > Meta description", "Next.js `app/services/page.tsx` metadata export").
2. **Before.** What is there now, quoted.
3. **After.** The exact replacement, ready to paste.
4. **Check.** How to confirm it worked (Rich Results Test, Schema.org validator, view source, Search Console URL inspection, fetch robots.txt).

Group fixes into **Quick wins** (under an hour, no developer), **Developer tasks** and **Content tasks**. Order each group by impact.

## Fix library

### Titles and meta descriptions

Title pattern: `Primary topic in City | Brand` or `Service for Audience | Brand`. Keep 30 to 60 characters. Meta description: what the page offers, who it is for, one concrete detail, and an action. Keep 120 to 160 characters. Write one per page; never reuse.

### Headings

One H1 that names the page topic in plain words. H2s phrased as the questions customers ask where the content allows.

### JSON-LD schema

Always JSON-LD in a `<script type="application/ld+json">` block. Fill only with facts from the site or the owner; mark gaps `[CONFIRM: ...]`. Validate before handing off.

Pick types by page:

| Page | Types |
|---|---|
| Homepage | `Organization` or the most specific `LocalBusiness` subtype, plus `WebSite` |
| Service page | `Service` with `provider`, `areaServed`, `offers` if prices are public |
| Location page | `LocalBusiness` subtype with `address`, `geo`, `openingHoursSpecification`, `areaServed` |
| FAQ section | `FAQPage` (adds machine clarity; Google stopped showing FAQ rich results for all sites on May 7, 2026) |
| Blog post | `Article` or `BlogPosting` with `author` as a `Person` that has a `url` |
| Product | `Product` with `offers`, and `aggregateRating` only if the reviews are real and shown on the page |
| Any page below the homepage | `BreadcrumbList` |

Organization template:

```json
{
  "@context": "https://schema.org",
  "@type": "Organization",
  "@id": "https://example.com/#organization",
  "name": "Business Name",
  "url": "https://example.com/",
  "logo": "https://example.com/logo.png",
  "description": "One plain sentence on what the business does and for whom.",
  "foundingDate": "[CONFIRM: year]",
  "founder": { "@type": "Person", "name": "[CONFIRM: founder name]" },
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "",
    "addressLocality": "",
    "addressRegion": "",
    "postalCode": "",
    "addressCountry": "US"
  },
  "contactPoint": {
    "@type": "ContactPoint",
    "telephone": "",
    "contactType": "customer service"
  },
  "sameAs": [
    "https://www.linkedin.com/company/...",
    "https://www.instagram.com/...",
    "https://www.google.com/maps?cid=..."
  ]
}
```

Use the same `@id` everywhere the organization is referenced so engines connect pages to one entity. Remove empty fields before shipping.

FAQPage template:

```json
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "How much does X cost?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "The same answer text that is visible on the page."
      }
    }
  ]
}
```

The answer text in schema must match what is visible on the page.

### robots.txt for AI visibility

Default recommendation: allow AI search crawlers so the business can be cited, and let the owner decide on training crawlers. Present the choice in one sentence, then give the file.

```
# Search engines, AI search and answer crawlers (needed to be found and cited)
User-agent: Googlebot
User-agent: Bingbot
User-agent: OAI-SearchBot
User-agent: Claude-SearchBot
User-agent: PerplexityBot
Disallow: /admin/

# AI training crawlers (owner's choice: to opt out, use "Disallow: /")
User-agent: GPTBot
User-agent: ClaudeBot
User-agent: Google-Extended
Disallow: /admin/

# Everyone else
User-agent: *
Disallow: /admin/

Sitemap: https://example.com/sitemap.xml
```

Notes to pass along. A crawler that has its own group ignores the `*` group, so repeat every private-path `Disallow` in each group. Anything not disallowed is allowed. robots.txt is a crawl request, not access control: keep private pages behind a login. Google AI Overviews use regular Googlebot, so blocking Google-Extended does not remove a site from AI Overviews. User-triggered fetchers such as ChatGPT-User and Claude-User act on a person's live request and may not follow robots.txt. Crawler names change; check the vendor documentation if the list is more than a few months old. Keep the existing `Disallow` rules that protect private areas.

### llms.txt (optional)

A plain Markdown file at `/llms.txt` that summarizes the business and links its key pages. No major engine has confirmed using it, so present it as a cheap, optional extra.

```
# Business Name

> One or two sentences on what the business does, for whom, and where.

## Services
- [Service one](https://example.com/services/one): one line on it
- [Service two](https://example.com/services/two): one line on it

## About
- [About us](https://example.com/about): founders, history, credentials
- [Contact](https://example.com/contact): phone, email, hours, address

## Answers
- [FAQ](https://example.com/faq): pricing, process, timelines
```

### Internal links, alt text, canonicals, redirects

- Link every service page from the homepage and from related services, with anchor text that names the service.
- Alt text describes the image in plain words. Skip "image of".
- Each page's canonical points to its own preferred URL unless it is a true duplicate.
- Broken or moved URLs get a 301 to the closest live page.

### Off-site and entity fixes

These often move GEO more than on-site edits.

- Claim and complete the Google Business Profile, Bing Places and Apple Business Connect with identical NAP.
- List the business on the directories that rank for its category in search results, with identical NAP.
- Get the business named on independent pages AI engines already cite for the category: "best of" lists, local press, industry associations, community threads. Never fake these.
- Ask happy customers for reviews on the platforms that show up in search for the business name.

## Developer handoff spec

When the site has a developer or uses an AI coding agent, end with a spec block they can paste. Keep it tool-agnostic.

```
PROPER SEARCH HANDOFF: [Business Name] [date]

Context: [one paragraph from the business profile]

Tasks (do in order):
1. [Task title]
   Files or CMS area: [...]
   Change: [exact change, code included]
   Done when: [validation check]
2. ...

Do not change: [anything the owner wants left alone]
Verify after deploy: Rich Results Test on [URLs], fetch /robots.txt, Search Console URL inspection on [URLs].
```
