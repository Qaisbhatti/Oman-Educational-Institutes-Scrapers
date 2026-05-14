# Oman Education Institutes Scraper

Scrapes directory data for educational institutions in Oman from two public sources and produces clean JSON / CSV / XLSX outputs.

| Dataset | Source | Records |
|---|---|---|
| Schools | [omanschoolfinder.com](https://www.omanschoolfinder.com/) | ~1,822 |
| Universities | [unirank.org/om](https://www.unirank.org/om/a-z/) | ~30 |

## Output schema

Each record (schools and universities) has the same top-level shape:

```jsonc
{
  "school_name": "...",           // or "name" for universities
  "location": "Wilaya, Zone, Village",
  "latitude": "23.5880",
  "longitude": "58.3829",
  "school_details": { ... },      // or "university_details"
  "contact_info": {
    "phone": "...",
    "email": "...",
    "website": "...",
    "instagram": "...",
    // optional: facebook, twitter, whatsapp, linkedin, youtube, ...
  },
  "reviews": 0
}
```

## Project layout

```
.
├── schools/
│   ├── scraper.py          # entry point — paginates list API, fetches detail pages
│   ├── scrape_all.py       # RSC detail-page parsing
│   └── parse_page.py       # low-level RSC payload helpers
├── universities/
│   └── api.py              # list + detail + map scraping (uniRank)
├── flatten.py              # JSON -> CSV / XLSX flattener
├── oman_schools.json       # final schools output
├── oman_universities.json  # final universities output
├── oman_schools_data/      # flattened schools (.csv, .xlsx)
└── oman_universities_data/ # flattened universities (.csv, .xlsx)
```

## Install

```bash
python -m venv venv
venv\Scripts\activate         # Windows
# source venv/bin/activate    # macOS / Linux
pip install -r requirements.txt
```

## Run

### Schools

From the project root:

```bash
python -m schools.scraper
```

Writes to `schools_scraped.json` in the current directory. The scraper is **resumable** — if the output file already exists, slugs already present are skipped on the next run.

Tunables in `schools/scraper.py`:
- `MAX_SCHOOLS` — hard cap (default `1822`, the site's known total)
- `delay` in `main()` — pause between detail-page fetches (default `0.6s`)

### Universities

From the `universities/` directory:

```bash
cd universities
python api.py
```

The `__main__` block runs the detail-fetching pass. To re-fetch the directory listing first, uncomment `get_universities_links()` and `parse_universities()` at the top of the block.

Outputs `oman_universities.json` in the current directory.

### Flatten to CSV / XLSX

From the project root:

```bash
python flatten.py
```

Reads `oman_schools.json` and writes `oman_schools_data/oman_schools.csv` and `.xlsx`. The universities dataset is configured in the same script (commented out by default) — uncomment the entry in `datasets` to flatten that one too.

## Notes

- Both sites are public-facing directories; rate limits are respected via the per-request `delay` settings.
- The schools site is a Next.js app — `scrape_all.py` parses React Server Components (RSC) payloads using content-based anchors so it survives row-order changes between deployments.
- The universities site is server-rendered HTML; `api.py` uses BeautifulSoup with `itemprop` selectors and labelled panel headings.
