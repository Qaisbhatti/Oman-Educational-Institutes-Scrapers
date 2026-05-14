"""End-to-end scraper for omanschoolfinder.com.

1. Paginate through /api/schools to list every school.
2. For each school slug, fetch the RSC detail page.
3. Parse it with the helpers in scrape_all.py and keep only:
   url, school_details (School Type, Student Gender, Grades, Grade Type, Working Period),
   contact_info (phone/email/website/instagram always; other socials only if present),
   reviews (integer count).
4. Resumable: skips slugs already present in the output file.
"""

import json
import os
import sys
import time

import requests

from schools.scrape_all import fetch_school_page, parse_detail_text

# Windows consoles default to cp1252 — force UTF-8 so non-latin school names
# don't crash the print loop.
for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


LIST_URL = "https://www.omanschoolfinder.com/api/schools"
MAX_SCHOOLS = 1822  # hard cap — the site exposes at most 1822 schools

LIST_HEADERS = {
    "sec-ch-ua-platform": '"Windows"',
    "Referer": "https://www.omanschoolfinder.com/schools?lang=en",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36"
    ),
    "sec-ch-ua": '"Google Chrome";v="147", "Not.A/Brand";v="8", "Chromium";v="147"',
    "sec-ch-ua-mobile": "?0",
}


def pagination_api(
    session: requests.Session,
    page_size: int = 100,
    start_offset: int = 0,
    max_schools: int = MAX_SCHOOLS,
):
    """Yield schools one-by-one, fetching the list API page by page.

    The endpoint returns `hasMore` and `total` alongside the `schools` list, so
    we stop as soon as the server says there's nothing left. We also hard-stop
    once `max_schools` items have been yielded.
    """
    offset = start_offset
    yielded = 0
    while yielded < max_schools:
        remaining = max_schools - yielded
        batch = min(page_size, remaining)
        params = {"offset": str(offset), "limit": str(offset + batch)}
        for attempt in range(3):
            try:
                resp = session.get(LIST_URL, params=params, headers=LIST_HEADERS, timeout=30)
                resp.raise_for_status()
                data = resp.json()
                break
            except Exception as e:
                if attempt == 2:
                    raise
                print(f"  list-api retry {attempt + 1}: {e}", file=sys.stderr)
                time.sleep(1.5)

        schools = data.get("schools") or []
        total = data.get("total")
        if not schools:
            break

        print(
            f"page offset={offset}: {len(schools)} schools "
            f"(total={total}, hasMore={data.get('hasMore')})"
        )
        for s in schools:
            yield s
            yielded += 1
            if yielded >= max_schools:
                return

        if not data.get("hasMore"):
            break
        offset += batch


def main():
    out_path = "schools_scraped.json"
    delay = 0.6  # seconds between detail-page fetches

    session = requests.Session()
    results = []
    errors = []
    done_slugs = set()

    # Resume: if the output file already exists, keep what's there and skip
    # those slugs on this run.
    if os.path.exists(out_path):
        try:
            with open(out_path, "r", encoding="utf-8") as f:
                existing = json.load(f)
            if isinstance(existing, list):
                results = existing
                for item in existing:
                    url = item.get("url") if isinstance(item, dict) else None
                    if isinstance(url, str) and "/schools/" in url:
                        done_slugs.add(url.rsplit("/schools/", 1)[-1])
                print(f"Resuming — {len(results)} schools already saved, skipping those.")
        except Exception as e:
            print(f"Could not load existing {out_path}: {e}", file=sys.stderr)

    for i, s in enumerate(pagination_api(session), 1):
        slug = s.get("slug")
        name = s.get("nameEn") or slug
        if not slug:
            errors.append({"index": i, "error": "missing slug", "raw": s})
            continue
        if slug in done_slugs:
            continue
        print(f"[{i}] {slug} — {name}")
        try:
            text = fetch_school_page(session, slug)
            parsed = parse_detail_text(text, slug_hint=slug)
            # List-API record `s` already carries nameEn, wilaya, zoneName,
            # village, lat/lng. Shape: school_name + location (string) +
            # latitude + longitude at the top, reviews as an integer count.
            location = ", ".join(
                v for v in (s.get("wilaya"), s.get("zoneName"), s.get("village")) if v
            )
            lat, lng = s.get("latitude"), s.get("longitude")
            enriched = {
                "school_name": s.get("nameEn") or "",
                "location": location,
                "latitude": str(lat) if lat is not None else "",
                "longitude": str(lng) if lng is not None else "",
            }
            enriched.update(parsed)
            rv = enriched.get("reviews")
            enriched["reviews"] = len(rv) if isinstance(rv, list) else 0
            results.append(enriched)
            done_slugs.add(slug)
        except Exception as e:
            print(f"  ERROR: {e}", file=sys.stderr)
            errors.append({"slug": slug, "error": str(e)})
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        time.sleep(delay)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\nDone. Wrote {out_path}: {len(results)} schools, {len(errors)} errors")
    if errors:
        for e in errors:
            print(f"  ! {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
